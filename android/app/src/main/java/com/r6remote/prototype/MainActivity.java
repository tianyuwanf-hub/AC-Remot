package com.r6remote.prototype;
import android.app.Activity;
import android.os.Bundle;
import android.graphics.Color;
import android.net.Uri;
import android.webkit.*;
import java.io.*;
import java.util.*;

public final class MainActivity extends Activity {
    private static final String HOST = "appassets.androidplatform.net";
    private static final String HOME = "https://" + HOST + "/assets/index.html";
    private WebView web;
    private RelayBridge relay;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(Color.rgb(22,45,68));
        getWindow().setNavigationBarColor(Color.rgb(22,45,68));
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(22,45,68));
        setContentView(web);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setJavaScriptCanOpenWindowsAutomatically(false);
        s.setSupportMultipleWindows(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        relay = new RelayBridge(this, web);
        web.addJavascriptInterface(relay, "R6Relay");
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                return !HOME.equals(req.getUrl().toString());
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return !HOME.equals(url);
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
                return load(req.getUrl(), req.getMethod());
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, String url) {
                return load(Uri.parse(url), "GET");
            }
        });
        web.loadUrl(HOME);
    }
    @Override protected void onDestroy() {
        if (relay != null) relay.close();
        if (web != null) { web.removeJavascriptInterface("R6Relay"); web.destroy(); }
        super.onDestroy();
    }
    @Override public void onBackPressed() {
        web.evaluateJavascript("(function(){return !!(window.R6 && window.R6.back && window.R6.back());})()", consumed -> {
            if (!"true".equals(consumed)) super.onBackPressed();
        });
    }
    private WebResourceResponse load(Uri uri, String method) {
        if ("GET".equals(method) && HOME.equals(uri.toString())) {
            try {
                Map<String,String> headers = new HashMap<>();
                headers.put("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; form-action 'none'; base-uri 'none'");
                headers.put("Cache-Control", "no-store");
                return new WebResourceResponse("text/html", "UTF-8", 200, "OK", headers, getAssets().open("index.html"));
            } catch (IOException e) { return failure(500,"Missing local resource"); }
        }
        return failure(403,"Blocked WebView resource");
    }
    private WebResourceResponse failure(int status, String reason) {
        return new WebResourceResponse("text/plain","UTF-8",status,reason,Collections.emptyMap(),new ByteArrayInputStream(new byte[0]));
    }
}