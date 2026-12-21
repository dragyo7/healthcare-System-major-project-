package com.abhyudaya.medai;

import android.content.pm.ApplicationInfo;
import android.os.Bundle;
import android.webkit.WebSettings;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        // The app page is served from https://localhost, so the WebView blocks plain-HTTP API
        // calls as mixed content. Debug builds talk to a local HTTP backend (emulator host
        // 10.0.2.2, or localhost via adb reverse), so they allow it; network_security_config.xml
        // still limits cleartext to those loopback hosts. Release builds keep the WebView
        // default and need an HTTPS backend (DEC-088).
        if ((getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0) {
            bridge.getWebView().getSettings().setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        }
    }
}
