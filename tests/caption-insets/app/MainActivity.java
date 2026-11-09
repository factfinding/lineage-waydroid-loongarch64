package org.waydroid.captionprobe;

import android.app.Activity;
import android.content.res.Configuration;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.os.Bundle;
import android.util.DisplayMetrics;
import android.util.Log;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.widget.FrameLayout;

/** Exercises metric-sized legacy content and layout-sized content at arbitrary caption heights. */
public final class MainActivity extends Activity {
    private FrameLayout root;
    private View content;
    private boolean metricSized;
    private boolean transparent;
    private final Paint paint = new Paint();

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        metricSized = getIntent().getBooleanExtra("metrics", true);
        transparent = getIntent().getBooleanExtra("transparent", false);
        root = new FrameLayout(this);
        if (transparent) {
            getWindow().getInsetsController().setSystemBarsAppearance(
                    WindowInsetsController.APPEARANCE_TRANSPARENT_CAPTION_BAR_BACKGROUND,
                    WindowInsetsController.APPEARANCE_TRANSPARENT_CAPTION_BAR_BACKGROUND);
            root.setOnApplyWindowInsetsListener((v, insets) -> {
                root.setPadding(0, insets.getInsets(WindowInsets.Type.captionBar()).top, 0, 0);
                return WindowInsets.CONSUMED;
            });
        }
        content = new View(this) {
            @Override protected void onDraw(Canvas c) {
                c.drawColor(Color.rgb(20, 45, 90));
                paint.setColor(Color.YELLOW);
                c.drawRect(0, 0, getWidth(), 6, paint);
                paint.setColor(Color.GREEN);
                c.drawRect(0, getHeight() - 24, getWidth(), getHeight(), paint);
                paint.setColor(Color.WHITE);
                paint.setTextSize(24);
                c.drawText((metricSized ? "Metric-sized" : "Layout-sized") + " "
                        + getWidth() + " x " + getHeight(), 20, 50, paint);
                c.drawText("Bottom green strip must be visible and clickable", 20, 90, paint);
            }
            @Override public boolean onTouchEvent(MotionEvent e) {
                if (e.getActionMasked() == MotionEvent.ACTION_UP) {
                    Log.i("CaptionProbe", "CLICK x=" + e.getX() + " y=" + e.getY()
                            + " bottom=" + (e.getY() >= getHeight() - 24));
                }
                return true;
            }
        };
        root.addView(content, new FrameLayout.LayoutParams(-1, -1));
        root.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob) -> report());
        setContentView(root);
        updateSize();
        root.postDelayed(this::updateSize, 100);
    }

    @Override public void onConfigurationChanged(Configuration config) {
        super.onConfigurationChanged(config);
        updateSize();
        root.postDelayed(this::updateSize, 100);
    }

    private void updateSize() {
        DisplayMetrics metrics = new DisplayMetrics();
        getWindowManager().getDefaultDisplay().getMetrics(metrics);
        content.setLayoutParams(new FrameLayout.LayoutParams(-1,
                metricSized ? metrics.heightPixels : -1));
        root.post(this::report);
    }

    private void report() {
        DisplayMetrics metrics = new DisplayMetrics();
        getWindowManager().getDefaultDisplay().getMetrics(metrics);
        WindowInsets insets = getWindow().getDecorView().getRootWindowInsets();
        int caption = insets == null ? -1 : insets.getInsets(WindowInsets.Type.captionBar()).top;
        Log.i("CaptionProbe", "GEOMETRY task=" + getTaskId() + " metricsMode=" + metricSized
                + " metrics=" + metrics.widthPixels + "x" + metrics.heightPixels
                + " window=" + getWindowManager().getCurrentWindowMetrics().getBounds()
                + " root=" + root.getWidth() + "x" + root.getHeight()
                + " content=" + content.getWidth() + "x" + content.getHeight()
                + " caption=" + caption + " density=" + metrics.densityDpi);
    }
}
