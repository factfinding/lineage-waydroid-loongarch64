package org.waydroid.touchcompatprobe;

import android.app.Activity;
import android.os.Bundle;
import android.util.Log;
import android.view.MotionEvent;
import android.widget.TextView;

import java.util.ArrayDeque;

/** Logs every pointer event the activity receives, touch and generic alike. */
public class MainActivity extends Activity {
    private static final String TAG = "TouchCompatProbe";
    private final ArrayDeque<String> recent = new ArrayDeque<>();
    private TextView view;

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        view = new TextView(this);
        view.setTextSize(14);
        view.setText("Pointer event probe\nClick anywhere; the last events show here.");
        setContentView(view);
    }

    private void record(String kind, MotionEvent event) {
        StringBuilder text = new StringBuilder();
        text.append(kind)
                .append(' ').append(MotionEvent.actionToString(event.getActionMasked()))
                .append(" src=0x").append(Integer.toHexString(event.getSource()))
                .append(" tool=").append(event.getToolType(0))
                .append(" buttons=0x").append(Integer.toHexString(event.getButtonState()))
                .append(" actionButton=0x").append(Integer.toHexString(event.getActionButton()))
                .append(" n=").append(event.getPointerCount())
                .append(" hist=").append(event.getHistorySize())
                .append(String.format(" xy=(%.1f,%.1f) raw=(%.1f,%.1f)",
                        event.getX(), event.getY(), event.getRawX(), event.getRawY()))
                .append(String.format(" rel=(%.1f,%.1f) dev=%d t=%d",
                        event.getAxisValue(MotionEvent.AXIS_RELATIVE_X),
                        event.getAxisValue(MotionEvent.AXIS_RELATIVE_Y),
                        event.getDeviceId(), event.getEventTime()));
        String line = text.toString();
        Log.i(TAG, line);
        recent.addLast(line);
        while (recent.size() > 16) recent.removeFirst();
        view.setText(String.join("\n", recent));
    }

    @Override
    public boolean dispatchTouchEvent(MotionEvent event) {
        record("touch", event);
        return true;
    }

    @Override
    public boolean dispatchGenericMotionEvent(MotionEvent event) {
        record("generic", event);
        return true;
    }
}
