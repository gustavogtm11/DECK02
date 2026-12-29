package com.deck.pc;

import android.app.*;
import android.content.*;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.WindowManager;
import android.webkit.*;
import android.widget.EditText;

public class MainActivity extends Activity {
    private WebView web;
    private AlertDialog menu;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private boolean connected = false;
    private boolean everConnected = false;
    private boolean retrying = false;

    // A reconexão verifica o servidor sem substituir a página que o usuário está vendo.
    private final Runnable retry = new Runnable() {
        @Override public void run() {
            if (isFinishing() || url().isEmpty() || web == null) {
                retrying = false;
                return;
            }

            if (!everConnected) {
                // Antes da primeira conexão, ainda é seguro tentar abrir o endereço inicial.
                web.loadUrl(url());
            } else {
                // Depois da primeira conexão, nunca voltar automaticamente para a Home.
                checkConnection();
            }
            handler.postDelayed(this, 3500);
        }
    };

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        web = new WebView(this);
        web.setBackgroundColor(0xff20231a);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            @Override public void onPageFinished(WebView v, String address) {
                if (address != null && address.startsWith("http://") && address.contains(":8765/")) {
                    checkConnection();
                    if (!url().isEmpty()) startRetry();
                }
            }

            @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) {
                    connected = false;
                    // Se já conectou uma vez, preservamos a tela atual e apenas monitoramos
                    // o retorno do servidor. Não recarregamos a URL inicial.
                    if (!url().isEmpty()) startRetry();
                    else menu();
                }
            }
        });
        setContentView(web);
        if (url().isEmpty()) menu(); else { web.loadUrl(url()); startRetry(); }
    }

    private String url() { return getPreferences(MODE_PRIVATE).getString("url", ""); }

    private void checkConnection() {
        if (web == null || isFinishing()) return;
        web.evaluateJavascript(
            "fetch('/data'+location.search,{cache:'no-store'}).then(r=>r.ok?'ok':'bad').catch(()=> 'bad')",
            result -> {
                connected = "\"ok\"".equals(result);
                if (connected) everConnected = true;
            }
        );
    }

    private void open(String address) {
        connected = false;
        everConnected = false;
        getPreferences(MODE_PRIVATE).edit().putString("url", address).apply();
        web.loadUrl(address);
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
        super.onActivityResult(req, res, data);
        if (res == RESULT_OK && data != null) open(data.getStringExtra("url"));
        else menu();
    }

    @Override protected void onDestroy() {
        handler.removeCallbacks(retry);
        if (web != null) {
            web.stopLoading();
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }

    @Override public void onBackPressed() {
        if (web != null && web.canGoBack()) web.goBack();
        else menu();
    }
}