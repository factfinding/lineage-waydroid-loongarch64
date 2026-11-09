package org.example.vulkanprobe;
import android.app.Activity;
import android.os.Bundle;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.io.File;
import java.io.FileOutputStream;
public class MainActivity extends Activity implements SurfaceHolder.Callback {
 private TextView status; private boolean started=false; private volatile boolean alive=true;
 private native int run(Surface surface);
 @Override public void onCreate(Bundle b){super.onCreate(b);LinearLayout l=new LinearLayout(this);l.setOrientation(1);status=new TextView(this);status.setText("Vulkan test: waiting for isolated driver");l.addView(status);SurfaceView v=new SurfaceView(this);v.getHolder().addCallback(this);l.addView(v,new LinearLayout.LayoutParams(-1,0,1));setContentView(l);}
 public void surfaceCreated(SurfaceHolder h){}
 public void surfaceChanged(SurfaceHolder h,int f,int w,int height){if(started)return;started=true;new Thread(()->{String result;try{File go=new File(getFilesDir(),"go");long end=System.currentTimeMillis()+120000;while(!go.exists()&&alive&&System.currentTimeMillis()<end)Thread.sleep(100);if(!go.exists()||!alive)throw new Exception("test gate timed out or surface closed");System.loadLibrary("vkprobe");int rc=run(h.getSurface());result="RESULT="+rc;}catch(Throwable e){result="FAIL "+e;}android.util.Log.i("VulkanProbe",result);try(FileOutputStream out=new FileOutputStream(new File(getFilesDir(),"result"))){out.write(result.getBytes("UTF-8"));}catch(Exception e){android.util.Log.e("VulkanProbe","result write",e);}final String text=result;runOnUiThread(()->status.setText(text));},"VulkanProbeWorker").start();}
 public void surfaceDestroyed(SurfaceHolder h){alive=false;}
}
