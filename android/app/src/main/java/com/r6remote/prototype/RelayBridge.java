package com.r6remote.prototype;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.SharedPreferences;
import android.text.InputType;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.Toast;
import java.io.*;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.regex.Pattern;
import java.util.concurrent.*;
import javax.net.ssl.HttpsURLConnection;
import org.json.JSONObject;

public final class RelayBridge {
    private static final Pattern DEVICE = Pattern.compile("[A-Za-z0-9_-]{1,64}");
    private static final Pattern ID = Pattern.compile("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}");
    private final Activity activity;
    private final WebView web;
    private final SharedPreferences prefs;
    private final ScheduledExecutorService worker = Executors.newSingleThreadScheduledExecutor();
    private volatile Config config;
    private volatile boolean closed;
    private boolean dialog;
    private static final class Config {
        final URI base; final String device, token;
        Config(URI b, String d, String t) { base=b; device=d; token=t; }
    }
    RelayBridge(Activity activity, WebView web) {
        this.activity=activity; this.web=web;
        prefs=activity.getSharedPreferences("server", Activity.MODE_PRIVATE);
    }
    void close() { closed=true; config=null; worker.shutdownNow(); }
    private void js(String code) {
        activity.runOnUiThread(() -> { if (!closed) web.evaluateJavascript(code, null); });
    }
    private void result(String id,String status,String error) {
        try {
            JSONObject o=new JSONObject().put("id",id).put("status",status);
            if(error!=null) o.put("errorCode",error);
            js("window.R6&&window.R6.onRelayStatus&&window.R6.onRelayStatus("+o.toString()+")");
        } catch(Exception ignored) {}
    }
    private void ready(boolean on) {
        js("window.R6&&window.R6.setRelayReady&&window.R6.setRelayReady("+on+");window.R6Timer&&window.R6Timer.setSyncAvailable("+on+");");
    }
    private EditText input(LinearLayout panel,String hint,String value,int type) {
        EditText e=new EditText(activity); e.setHint(hint); e.setSingleLine(true); e.setInputType(type); e.setText(value);
        panel.addView(e); return e;
    }
    @JavascriptInterface public void configure() {
        activity.runOnUiThread(() -> {
            if (closed || dialog) return;
            dialog=true;
            LinearLayout p=new LinearLayout(activity); p.setOrientation(LinearLayout.VERTICAL);
            int pad=(int)(20*activity.getResources().getDisplayMetrics().density); p.setPadding(pad,0,pad,0);
            EditText url=input(p,"HTTPS 地址，例如 https://r6.example.com",prefs.getString("url",""),InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);
            EditText dev=input(p,"R6 设备 ID",prefs.getString("device",""),InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
            EditText tok=input(p,"App 访问令牌（仅在本次打开时保存）","",InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);
            AlertDialog d=new AlertDialog.Builder(activity).setTitle("设置 R6 服务器")
              .setMessage("只有点确认发送后，才会把控制指令发到你填的服务器。")
              .setView(p).setPositiveButton("启用服务器",null).setNeutralButton("离线演示",(x,y)->{config=null;ready(false);})
              .setNegativeButton("取消",null).create();
            d.setOnDismissListener(x->dialog=false);
            d.show();
            d.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{
                try {
                    URI base = new URI(url.getText().toString().trim());
                    String device=dev.getText().toString().trim(), token=tok.getText().toString().trim();
                    if (!"https".equalsIgnoreCase(base.getScheme()) || base.getHost()==null || base.getUserInfo()!=null
                        || base.getQuery()!=null || base.getFragment()!=null
                        || !(base.getRawPath().isEmpty() || "/".equals(base.getRawPath()))
                        || base.getPort()>65535 || base.getPort()==0 || !DEVICE.matcher(device).matches()
                        || !token.matches("[A-Za-z0-9._~+/=-]{16,512}")) throw new IllegalArgumentException();
                    config=new Config(base,device,token);
                    prefs.edit().putString("url",base.toString()).putString("device",device).apply();
                    ready(true); d.dismiss();
                } catch(Exception e) {
                    Toast.makeText(activity,"请核对 HTTPS 地址、设备 ID 和令牌。",Toast.LENGTH_SHORT).show();
                }
            });
        });
    }
    private void planState(Config c,String snapshot,String state) {
        if (closed || config!=c) return;
        js("window.R6Timer&&window.R6Timer.setSyncStatus("+JSONObject.quote(state)+",JSON.parse("+JSONObject.quote(snapshot)+"));");
    }
    @JavascriptInterface public void syncPlans(String snapshot) {
        Config c=config;
        if (closed || c==null || snapshot==null || snapshot.getBytes(StandardCharsets.UTF_8).length>16384) return;
        try { new JSONObject(snapshot); } catch(Exception bad) {return;}
        activity.runOnUiThread(() -> {
            if (closed || config!=c || dialog) return;
            dialog=true;
            AlertDialog d=new AlertDialog.Builder(activity).setTitle("同步这台手机的定时计划？")
              .setMessage("会替换 R6 上已同步的整份定时。控制器确认保存后，仍需时钟有效、未手动暂停，且空调红外协议可用才能执行。")
              .setNegativeButton("取消",null).setPositiveButton("同步",(x,y)->{
                  if (closed || config != c) return;
                  // Recheck the *current* immutable UI snapshot after the Android
                  // confirmation dialog. A stale or conflicting set never leaves.
                  String check = "!!(window.R6Timer && window.R6Timer.canSync(JSON.parse("
                          + JSONObject.quote(snapshot) + ")))";
                  web.evaluateJavascript(check, value -> {
                      if (closed || config != c) return;
                      if (!"true".equals(value)) {
                          planState(c, snapshot, "failed");
                          Toast.makeText(activity, "定时计划已变更或有冲突，请检查后重新同步。", Toast.LENGTH_SHORT).show();
                          return;
                      }
                      planState(c,snapshot,"syncing");
                      try { worker.execute(() -> {
                          if (closed || config != c) return;
                          try {
                              JSONObject res=planRequest(c,snapshot);
                              int revision=res.getInt("revision");
                              if(revision<1)throw new IOException();
                              if(res.getInt("confirmedRevision")==revision)planState(c,snapshot,"confirmed");
                              else {planState(c,snapshot,"saved");planPoll(c,snapshot,revision,0);}
                          } catch(Exception e){planState(c,snapshot,"failed");}
                      }); } catch(RejectedExecutionException ignored) {}
                  });
              }).create();
            d.setOnDismissListener(x->dialog=false);
            d.show();
        });
    }
    private void planPoll(Config c,String snapshot,int revision,int attempt) {
        if(closed||config!=c||attempt>=8)return;
        try {worker.schedule(()->{
            if(closed||config!=c)return;
            try{
                JSONObject res=planRequest(c,null);
                if(res.getInt("revision")!=revision){planState(c,snapshot,"failed");return;}
                if(res.getInt("confirmedRevision")==revision){planState(c,snapshot,"confirmed");return;}
            }catch(Exception ignored){}
            planPoll(c,snapshot,revision,attempt+1);
        },2,TimeUnit.SECONDS);}catch(RejectedExecutionException ignored){}
    }
    private JSONObject planRequest(Config c,String snapshot) throws Exception {
        String path="/v1/devices/"+c.device+"/plans";
        HttpsURLConnection conn=(HttpsURLConnection)c.base.resolve(path).toURL().openConnection();
        try {
            conn.setUseCaches(false);conn.setInstanceFollowRedirects(false);
            conn.setConnectTimeout(5000);conn.setReadTimeout(5000);
            conn.setRequestProperty("Authorization","Bearer "+c.token);
            conn.setRequestProperty("Accept","application/json");
            if(snapshot!=null){
                byte[] bytes=snapshot.getBytes(StandardCharsets.UTF_8);
                conn.setRequestMethod("PUT");conn.setDoOutput(true);
                conn.setFixedLengthStreamingMode(bytes.length);
                conn.setRequestProperty("Content-Type","application/json");
                try(OutputStream out=conn.getOutputStream()){out.write(bytes);}
            }
            int code=conn.getResponseCode();
            if(code!=200&&code!=202)throw new IOException();
            try(InputStream in=conn.getInputStream()){
                ByteArrayOutputStream b=new ByteArrayOutputStream();byte[] buf=new byte[512];int n;
                while((n=in.read(buf))!=-1){if(b.size()+n>2048)throw new IOException();b.write(buf,0,n);}
                return new JSONObject(new String(b.toByteArray(),StandardCharsets.UTF_8));
            }
        } finally {conn.disconnect();}
    }
    @JavascriptInterface public void submit(String json) {
        Config c=config;
        if (closed || json==null || json.length()>4096) return;
        try {
            JSONObject body=new JSONObject(json);
            String id=body.getString("id");
            if(!ID.matcher(id).matches() || body.optJSONObject("target")==null) return;
            if(c==null) {result(id,"failed","server_not_configured");return;}
            worker.execute(()->{
                if (config!=c || closed) { result(id,"failed","configuration_changed");return; }
                String state=request(c,id,body.toString());
                if ("queued".equals(state)||"dispatched".equals(state)||"unknown".equals(state)) poll(c,id,0);
            });
        } catch(Exception ignored) {}
    }
    @JavascriptInterface public void status(String id) {
        Config c=config;
        if (c!=null && !closed && id!=null && ID.matcher(id).matches()) poll(c,id,0);
    }
    private void poll(Config c,String id,int attempt) {
        if (closed || config!=c || attempt>=12) return;
        try { worker.schedule(()->{
            if (closed || config!=c) return;
            String step=request(c,id,null);
            if ("queued".equals(step)||"dispatched".equals(step)||"unknown".equals(step)) poll(c,id,attempt+1);
        }, attempt==0?1:3, TimeUnit.SECONDS); } catch(RejectedExecutionException ignored) {}
    }
    private String request(Config c,String id,String body) {
        HttpsURLConnection conn=null;
        try {
            String path="/v1/devices/"+c.device+"/commands"+(body==null?"/"+id:"");
            conn=(HttpsURLConnection)c.base.resolve(path).toURL().openConnection();
            conn.setUseCaches(false);conn.setInstanceFollowRedirects(false);
            conn.setConnectTimeout(5000);conn.setReadTimeout(5000);
            conn.setRequestProperty("Authorization","Bearer "+c.token);
            conn.setRequestProperty("Accept","application/json");
            if(body!=null) {
                byte[] bytes=body.getBytes(StandardCharsets.UTF_8);
                conn.setRequestMethod("POST");conn.setDoOutput(true);
                conn.setFixedLengthStreamingMode(bytes.length);
                conn.setRequestProperty("Content-Type","application/json");
                try(OutputStream out=conn.getOutputStream()){out.write(bytes);}
            }
            int status=conn.getResponseCode();
            if (status>=200 && status<300) {
                try(InputStream in=conn.getInputStream()) {
                    ByteArrayOutputStream buffer=new ByteArrayOutputStream();byte[] buf=new byte[1024];int n;
                    while((n=in.read(buf))!=-1){if(buffer.size()+n>8192) throw new IOException();buffer.write(buf,0,n);}
                    JSONObject o=new JSONObject(new String(buffer.toByteArray(),StandardCharsets.UTF_8));
                    String step=o.optString("status");
                    if(!id.equals(o.optString("id"))||!step.matches("queued|dispatched|emitted|failed|unknown|expired")) throw new IOException();
                    String reason=o.optString("errorCode","");
                    result(id,step,reason.matches("[a-z0-9_-]{1,64}")?reason:null);return step;
                }
            }
            if (body!=null && (status==400 || status==401 || status==403 || status==404 || status==409 || status==422 || status==429)) {
                result(id,"failed","http_"+status);return "failed";
            }
            if(body==null && (status==401 || status==403)) { result(id,"unknown","http_"+status); return "unauthorized"; }
        } catch (Exception ignored) {}
        finally {if(conn!=null) conn.disconnect();}
        result(id,"unknown","relay_no_confirmation");return "unknown";
    }
}
