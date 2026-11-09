package org.waydroid.seamlessprobe;

import android.app.Activity;
import android.content.ContextWrapper;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.os.Bundle;
import android.os.Handler;
import android.text.Editable;
import android.text.TextWatcher;
import android.util.Log;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.View;
import android.view.MotionEvent;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Two independently launched tasks exercise ordinary views and nested BLAST surfaces. */
public class MainActivity extends Activity {
    private final Handler handler = new Handler();
    private int frame;
    private View canvasView;
    private SurfaceView surfaceView;
    private TextView status;
    private final Paint paint = new Paint();
    private boolean isSurface;
    private final Runnable tick = new Runnable() {
        @Override public void run() {
            frame++;
            status.setText("Task " + getTaskId() + "  frame " + frame);
            if (surfaceView != null && surfaceView.getHolder().getSurface().isValid()) {
                Canvas c = surfaceView.getHolder().lockCanvas();
                if (c != null) {
                    drawFrame(c);
                    surfaceView.getHolder().unlockCanvasAndPost(c);
                }
            } else if (canvasView != null) {
                canvasView.invalidate();
            }
            if (frame % 20 == 0) Log.i("SeamlessProbe", "task=" + getTaskId()
                    + " surface=" + isSurface + " frame=" + frame);
            handler.postDelayed(this, 100);
        }
    };

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        isSurface = this instanceof SurfaceActivity;
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setPadding(24, 24, 24, 24);
        status = new TextView(this);
        status.setTextSize(22);
        layout.addView(status);
        EditText editor = new EditText(this);
        editor.setSingleLine(true);
        editor.setHint(isSurface ? "Surface input" : "Canvas input");
        editor.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) {
                Log.i("SeamlessProbe", "task=" + getTaskId() + " text=" + s);
            }
            @Override public void afterTextChanged(Editable s) {}
        });
        layout.addView(editor);
        if (isSurface) {
            // A wrapped context deliberately tests the case missed by instanceof Activity checks.
            surfaceView = new SurfaceView(new ContextWrapper(this));
            surfaceView.getHolder().addCallback(new SurfaceHolder.Callback() {
                @Override public void surfaceCreated(SurfaceHolder h) {}
                @Override public void surfaceChanged(SurfaceHolder h, int f, int w, int height) {
                    Log.i("SeamlessProbe", "task=" + getTaskId()
                            + " surfaceSize=" + w + "x" + height);
                }
                @Override public void surfaceDestroyed(SurfaceHolder h) {}
            });
            layout.addView(surfaceView, new LinearLayout.LayoutParams(-1, 0, 1));
        } else {
            canvasView = new View(this) {
                @Override protected void onDraw(Canvas c) { drawFrame(c); }
            };
            layout.addView(canvasView, new LinearLayout.LayoutParams(-1, 0, 1));
        }
        layout.addOnLayoutChangeListener((v, left, top, right, bottom,
                oldLeft, oldTop, oldRight, oldBottom) -> {
            if (right - left != oldRight - oldLeft || bottom - top != oldBottom - oldTop) {
                Log.i("SeamlessProbe", "task=" + getTaskId() + " contentSize="
                        + (right - left) + "x" + (bottom - top));
            }
        });
        setContentView(layout);
    }

    private void drawFrame(Canvas c) {
        c.drawColor(isSurface ? Color.rgb(26, 90, 150) : Color.rgb(30, 130, 85));
        paint.setColor(Color.WHITE);
        paint.setTextSize(32);
        c.drawText(isSurface ? "SurfaceView / BLAST" : "Canvas / View", 24, 60, paint);
        c.drawCircle(30 + (frame * 11) % Math.max(1, c.getWidth() - 60),
                c.getHeight() / 2f, 25, paint);
    }

    @Override protected void onStart() {
        super.onStart();
        handler.post(tick);
    }
    @Override protected void onStop() {
        handler.removeCallbacks(tick);
        super.onStop();
    }
    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        Log.i("SeamlessProbe", "task=" + getTaskId() + " focus=" + focused);
    }

    @Override public boolean dispatchTouchEvent(MotionEvent event) {
        if (event.getActionMasked() == MotionEvent.ACTION_DOWN
                || event.getActionMasked() == MotionEvent.ACTION_UP) {
            Log.i("SeamlessProbe", "task=" + getTaskId() + " pointer="
                    + MotionEvent.actionToString(event.getAction())
                    + " x=" + event.getX() + " y=" + event.getY());
        }
        return super.dispatchTouchEvent(event);
    }
}
