package com.deck.pc;

import android.app.*;
import android.content.*;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.WindowManager;
import android.webkit.*;
import android.widget.EditText;
import android.webkit.JavascriptInterface;
import android.app.ActivityManager;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Environment;
import android.os.StatFs;
import org.json.JSONObject;

public class MainActivity extends Activity {
    private WebView web;
    private AlertDialog menu;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private boolean connected = false;
    private boolean retrying = false;
    private final Runnable retry = new Runnable() {
        @Override public void run() {
            if (!connected && !url().isEmpty() && !isFinishing()) {
                web.loadUrl(url());
                handler.postDelayed(this, 3500);
            }
        }
    };

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        web = new WebView(this);
        web.setBackgroundColor(0xff20231a);
        web.getSettings().setJavaScriptEnabled(true);
        web.addJavascriptInterface(new AndroidBridge(), "DeckAndroid");
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            @Override public void onPageFinished(WebView v, String address) {
                if (address != null && address.startsWith("http://") && address.contains(":8765/")) {
                    v.evaluateJavascript("fetch('/data'+location.search).then(r=>r.ok?'ok':'bad').catch(()=> 'bad')", result -> {
                        if ("\"ok\"".equals(result)) {
                            connected = true;
                            retrying = false;
                            handler.removeCallbacks(retry);
                        } else {
                            connected = false;
                            startRetry();
                        }
                    });
                }
            }
            @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) {
                    connected = false;
                    if (!url().isEmpty()) startRetry();
                    else menu();
                }
            }
        });
        setContentView(web);
        if (url().isEmpty()) menu(); else { web.loadUrl(url()); startRetry(); }
    }

    private final class AndroidBridge {
        @JavascriptInterface public String getDeviceInfo() {
            try {
                JSONObject out = new JSONObject();
                Intent battery = registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
                int level = battery == null ? -1 : battery.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
                int scale = battery == null ? 100 : battery.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
                int status = battery == null ? -1 : battery.getIntExtra(BatteryManager.EXTRA_STATUS, -1);
                out.put("batteryPct", level < 0 || scale <= 0 ? JSONObject.NULL : Math.round(level * 100f / scale));
                out.put("charging", status == BatteryManager.BATTERY_STATUS_CHARGING || status == BatteryManager.BATTERY_STATUS_FULL);
                out.put("manufacturer", Build.MANUFACTURER == null ? "" : Build.MANUFACTURER);
                out.put("model", Build.MODEL == null ? "Android" : Build.MODEL);
                out.put("androidVersion", Build.VERSION.RELEASE == null ? "" : Build.VERSION.RELEASE);
                out.put("sdk", Build.VERSION.SDK_INT);
                ActivityManager.MemoryInfo memory = new ActivityManager.MemoryInfo();
                ((ActivityManager)getSystemService(ACTIVITY_SERVICE)).getMemoryInfo(memory);
                out.put("ramTotalMb", memory.totalMem / (1024L * 1024L));
                out.put("ramAvailableMb", memory.availMem / (1024L * 1024L));
                StatFs storage = new StatFs(Environment.getDataDirectory().getPath());
                long total = storage.getBlockSizeLong() * storage.getBlockCountLong();
                long free = storage.getBlockSizeLong() * storage.getAvailableBlocksLong();
                out.put("storageTotalGb", Math.round(total / 1073741824.0 * 10.0) / 10.0);
                out.put("storageFreeGb", Math.round(free / 1073741824.0 * 10.0) / 10.0);
                return out.toString();
            } catch (Exception e) { return "{}"; }
        }
    }

    private String url() { return getPreferences(MODE_PRIVATE).getString("url", ""); }

    private void open(String url) {
        connected = false;
        getPreferences(MODE_PRIVATE).edit().putString("url", url).apply();
        web.loadUrl(url);
        startRetry();
    }

    private void startRetry() {
        if (retrying || url().isEmpty()) return;
        retrying = true;
        handler.removeCallbacks(retry);
        handler.postDelayed(retry, 3500);
    }

    private void menu() {
        if (isFinishing() || (menu != null && menu.isShowing())) return;
        String[] items = {"Ler QR code", "Usar cabo USB", "Digitar endereço", "Tentar de novo"};
        menu = new AlertDialog.Builder(this).setTitle("Conectar ao PC").setItems(items, new DialogInterface.OnClickListener() {
            public void onClick(DialogInterface d, int i) {
                if (i == 0) startActivityForResult(new Intent(MainActivity.this, ScanActivity.class), 1);
                else if (i == 1 && !url().isEmpty()) open(url().replaceFirst("//[^/:]+", "//127.0.0.1"));
                else if (i == 3 && !url().isEmpty()) web.loadUrl(url());
                else type();
            }
        }).show();
    }

    private void type() {
        final EditText input = new EditText(this);
        input.setText(url().isEmpty() ? "http://192.168.0.10:8765/?token=" : url());
        new AlertDialog.Builder(this).setTitle("Endereço mostrado no PC").setView(input)
            .setPositiveButton("Conectar", new DialogInterface.OnClickListener() {
                public void onClick(DialogInterface d, int w) { open(input.getText().toString().trim()); }
            }).show();
    }

    @Override protected void onActivityResult(int req, int res, Intent data) {
        if (res == RESULT_OK && data != null) open(data.getStringExtra("url"));
        else menu();
    }

    @Override protected void onDestroy() {
        handler.removeCallbacks(retry);
        super.onDestroy();
    }
    @Override public void onBackPressed() { menu(); }
}
