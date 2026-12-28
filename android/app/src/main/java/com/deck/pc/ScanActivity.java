package com.deck.pc;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.hardware.Camera;
import android.os.Build;
import android.os.Bundle;
import android.view.*;
import android.widget.Toast;
import com.google.zxing.*;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.qrcode.QRCodeReader;

@SuppressWarnings("deprecation")
public class ScanActivity extends Activity implements SurfaceHolder.Callback, Camera.PreviewCallback {
    private Camera camera;
    private SurfaceView view;
    private long last;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        view = new SurfaceView(this);
        setContentView(view);
        view.getHolder().addCallback(this);
        if (Build.VERSION.SDK_INT >= 23 && checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{Manifest.permission.CAMERA}, 1);
    }

    @Override public void onRequestPermissionsResult(int code, String[] p, int[] result) {
        if (result.length > 0 && result[0] == PackageManager.PERMISSION_GRANTED) start(); else finish();
    }

    private void start() {
        if (camera != null || !view.getHolder().getSurface().isValid()) return;
        if (Build.VERSION.SDK_INT >= 23 && checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) return;
        try {
            camera = Camera.open();
            Camera.CameraInfo info = new Camera.CameraInfo();
            Camera.getCameraInfo(0, info);
            int rotation = getWindowManager().getDefaultDisplay().getRotation() * 90;
            camera.setDisplayOrientation((info.orientation - rotation + 360) % 360);
            Camera.Parameters params = camera.getParameters();
            if (params.getSupportedFocusModes().contains("continuous-picture")) {
                params.setFocusMode("continuous-picture");
                camera.setParameters(params);
            }
            camera.setPreviewDisplay(view.getHolder());
            camera.setPreviewCallback(this);
            camera.startPreview();
        } catch (Exception e) {
            Toast.makeText(this, "Não foi possível abrir a câmera", Toast.LENGTH_LONG).show();
            finish();
        }
    }

    private void stop() {
        if (camera == null) return;
        camera.setPreviewCallback(null);
        camera.release();
        camera = null;
    }

    public void onPreviewFrame(byte[] data, Camera c) {
        if (camera == null || System.currentTimeMillis() - last < 200) return;
        last = System.currentTimeMillis();
        Camera.Size s = c.getParameters().getPreviewSize();
        try {
            String text = new QRCodeReader().decode(new BinaryBitmap(new HybridBinarizer(
                new PlanarYUVLuminanceSource(data, s.width, s.height, 0, 0, s.width, s.height, false)))).getText();
            if (text.startsWith("http://") && text.contains("token=")) {
                stop();
                setResult(RESULT_OK, new Intent().putExtra("url", text));
                finish();
            }
        } catch (ReaderException e) { /* sem QR neste quadro */ }
    }

    public void surfaceCreated(SurfaceHolder h) { start(); }
    public void surfaceChanged(SurfaceHolder h, int f, int w, int height) { }
    public void surfaceDestroyed(SurfaceHolder h) { stop(); }
    @Override protected void onPause() { super.onPause(); stop(); }
    @Override protected void onResume() { super.onResume(); if (view != null) start(); }
}
