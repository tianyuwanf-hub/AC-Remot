# R6 v0.4 中转服务参考实现

手机确认后提交完整制冷/制热意图 → 服务器给指令编号并限时排队 → R6 使用 Wi-Fi 主动轮询服务 → 有适配器才发送飞利浦空调红外帧。本目录包含 **Python 标准库服务器、模拟控制器及 HTTP 测试**，不是对外已部署的服务或 ESP32 固件，也没有飞利浦红外码。只绑定 `127.0.0.1`。未配置真实红外协议时，模拟器默认拒绝并返回 `ir_profile_unconfigured`；`--pretend-emit` 仅显式模拟回执。

## 接口

JSON，带 `Authorization: Bearer <token>`。每台设备配置两个互不相同的随机令牌：App 令牌只可提交/查询，设备令牌只可领指令/回执。没有匿名注册、动态绑定或云账号收集。

| 方法与路径（前缀 `/v1/devices/{deviceId}`） | 身份 | 说明 |
| --- | --- | --- |
| `POST /commands` | App | 用户明确确认后提交 `{id,target}`，id 为 UUID v4。首次 202，同 ID 同内容 200。 |
| `GET /commands/{id}` | App | 查询 `{id,status,target,createdAt,expiresAt,updatedAt,errorCode?}`，时间均为 ISO 8601 UTC。 |
| `GET /state` | App | `{deviceId,online,lastCommand}`，最近 15 秒轮询过才在线，最后一条指令可为空。不是空调真实状态。 |
| `POST /poll` | 设备 | 可用空体或 `{}`；返回 `{command:null}` 或含 `attemptToken`、`remainingMs` 的指令。 |
| `POST /ack` | 设备 | `{id,attemptToken,status,errorCode?}`；接受 `emitted`（仅表示控制器报告发射完成）、`failed`、`unknown`。后两者必须附对应错误码。 |

示例 App 请求：

```json
{
  "id": "5a51bae8-e101-4e3c-b7ce-a4a9f242c100",
  "target": {"power":true,"mode":"cool","tempC":26,"fan":"auto","verticalSwing":false,"verticalPosition":"step3"}
}
```

- 模式：`heat`、`auto`、`fan`、`dry`、`cool`。风速：`auto`、`low`、`medium`、`high`。16–32℃ 是参考接口输入范围，不是飞利浦全机型能力声明。
- `verticalSwing`、`sleep`、`display`、`auxHeat` 为可选布尔值。省略表示未指定，布尔值表示明确的绝对意图，不是“切换一次”。`verticalPosition` 可选 `auto`、`step1`–`step5`；不能与 `verticalSwing:true` 同发。无左右扫风字段。
- 具体飞利浦室内机、原遥控器、红外协议、支持功能和组合尚待核对。如无法从该机型协议确定绝对/切换语义，或者无法保证省略字段不发生副作用，实际适配器必须拒绝该请求并且不发红外。没有通用占位帧。
- 中转服务只转发手动发射指令并保管定时计划；本版本温控只在手机离线试算，控制板定时执行由 Python 模型演示。

## 成对定时计划同步

| 方法与路径（同设备前缀） | 身份 | 功能 |
| --- | --- | --- |
| `PUT /plans` | App | 显式确认后存入整个定时快照；原样重复提交不会创建新版本；空计划也是明确的全量更新。 |
| `GET /plans` | App | 仅查版本和确认状态，不发送任何遥控指令。 |
| `GET /plan-config` | 设备 | 读取当前计划快照及版本，可与本机已保存版本比较。 |
| `POST /plan-ack` | 设备 | 仅在持久化成功后发送 `{"revision":N}`；不接受旧版本回执。 |

快照使用北京时间：`{"schemaVersion":1,"timeZone":"Asia/Shanghai","plans":[...]}`。每个计划带
`id`、`enabled`、`repeat`（`once|daily|weekly`）、至少一个 `onTime` 或 `offTime`（`HH:mm`）。
单次带 `date`，每周带 `weekdays`（周一为 1）。存在开机时间时必须带 `onTarget` 和 `power:true`。
若同一计划关机时间比开机时间早，关机跨到次日。开启/关闭时间完全相同不允许。最多 24 条。

0.4.0 使用上级目录的 plan_windows.py 校验启用项。开关分钟均计入保留时段，单独开关仅占当分钟。跨夜部分按次日实际日期和星期比对。即使目标相同也拒绝重叠。PUT 被拒时返回 422 plan_time_conflict，原修订和回执均不变。若旧库存在冲突或无效数据，读取和确认返回 409 stored_plan_requires_repair，保留原记录，接受显式提交的更正快照。

回执含 `revision` 与 `confirmedRevision`；只有值相同且大于 0 才能显示“控制板已保存”。
保存在服务器不等于已到板，也不创建即时红外指令。板端收到新版本需原子落盘，时钟可信才能触发，
手动控制后保持暂停、必须明确恢复，不补发错过的时刻。除已明确支持的红外动作外，模拟器不发真实红外。

## 重复、失联和回执

- 同一个设备唯一编号，原请求重复提交不重复发射，同 ID 不同内容返回 `409 id_payload_mismatch`。每台设备只允许一个未结束的指令；有冲突返回 `409 command_pending`。
- 候选指令排队时为 `queued`，设备首次领取原子标记为 `dispatched`。默认 30 秒有效期，离线过期为 `expired`；领后无回执为 `unknown`，不会重投。回执需匹配本次领取令牌；重复的同一正确回执无副作用。
- App 提交超时仅按同一编号查询，**不静默新建或重发**；查不到不视作已经失败。若用户确实要再发，须重新确认。App 应清楚区分“已排队”“已下发”“控制器报告已发射”“结果不明”等，不宣称空调已经执行。
- 真机使用单调时钟，从 `remainingMs` 保守扣减本次轮询完整耗时。只有在时限内且明确支持请求意图才发；将已开工指令编号持久化以在本地崩溃后不重发。只允许重传相同回执，不重发红外。仅确定未发才用 `failed`；驱动中途失败、无法确定是否发完则用 `unknown`。
- `401 invalid_credentials`、`404 command_not_found`、`409` 冲突、`422` 请求字段无效。错误体统一为 `{"errorCode":"..."}`。

## 云端回环验证

在此目录执行：

```sh
python3 -m unittest -v
```

手工测试时，生成两枚独立随机令牌，不要复用或提交进仓库：

```sh
export R6_APP_TOKEN=$(python3 -c 'import secrets;print(secrets.token_urlsafe(32))')
export R6_DEVICE_TOKEN=$(python3 -c 'import secrets;print(secrets.token_urlsafe(32))')
export R6_RELAY_BINDINGS=$(python3 -c 'import json,os;print(json.dumps({"R6-demo":{"appToken":os.environ["R6_APP_TOKEN"],"deviceToken":os.environ["R6_DEVICE_TOKEN"]}}))')
python3 relay.py --db relay.sqlite3 &
RELAY_PID=$!
python3 simulator.py --watch
# 退出 simulator 后，kill "$RELAY_PID" 停止本机测试服务。
```

参考服务默认使用内存数据库；显式传 `--db` 可测试重启后的命令去重。数据库不保存明文令牌。正式部署需要经用户确认、独立的 HTTPS 网关/证书校验、可撤销和轮换的凭据、安全配对、限流、数据库备份和保留策略。不能直接把本参考服务公开到互联网。
