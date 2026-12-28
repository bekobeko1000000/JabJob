package com.jabjob.app;

import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import androidx.activity.EdgeToEdge;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    private static final String LINK_HOST = "app.jabjobs.com";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
        // Not white while the start page loads
        if (bridge != null) bridge.getWebView().setBackgroundColor(getColor(R.color.launch_background));
    }

    /**
     * A JabJob link tapped while the app is already open. The server's pages have no Capacitor
     * bridge on Android, so they can't hear about it: open the link here. While the built-in start
     * page is still showing, it opens the link itself (web/src/native.ts, watchLaunchLink).
     */
    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        Uri link = intent.getData();
        if (bridge == null || link == null || !Intent.ACTION_VIEW.equals(intent.getAction())) return;
        if (!"https".equals(link.getScheme()) || !LINK_HOST.equals(link.getHost())) return;
        String current = bridge.getWebView().getUrl();
        if (current == null || !LINK_HOST.equals(Uri.parse(current).getHost())) return;
        if (!current.equals(link.toString())) bridge.getWebView().loadUrl(link.toString());
    }
}
