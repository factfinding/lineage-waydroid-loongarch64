package org.waydroid.touchcompatprobe;

import android.app.Activity;
import android.os.Bundle;
import android.util.Log;
import android.view.MotionEvent;
import android.widget.TextView;

public class MainActivity extends Activity {
    private TextView view;

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        view = new TextView(this);
        view.setTextSize(24);
        view.setText("Mouse / touch source probe\nTap or drag to show delivered events.");
        setContentView(view);
    }

    @Override
    public boolean dispatchTouchEvent(MotionEvent event) {
        String message = "source=0x" + Integer.toHexString(event.getSource())
                + " action=" + event.getActionMasked();
        Log.i("TouchCompatProbe", message);
        view.setText(message);
        return true;
    }
}
