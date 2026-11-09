import static android.content.pm.ActivityInfo.INSETS_DECOUPLED_CONFIGURATION_ENFORCED;

import android.app.ActivityManager;
import android.app.ActivityTaskManager;
import android.graphics.Rect;
import android.window.WindowContainerTransaction;
import android.window.WindowOrganizer;

/** Root-side fixture: only modifies the private caption probe task. */
public final class TaskGeometry {
    public static void main(String[] args) throws Exception {
        int id = Integer.parseInt(args[1]);
        for (ActivityManager.RunningTaskInfo task :
                ActivityTaskManager.getService().getTasks(100, false, false, 0)) {
            if (task.taskId != id) continue;
            if ("info".equals(args[0])) {
                System.out.println(task.configuration);
                System.out.println("optOutEdgeToEdge=" + task.appCompatTaskInfo.hasOptOutEdgeToEdge()
                        + " decoupled=" + task.topActivityInfo.isChangeEnabled(INSETS_DECOUPLED_CONFIGURATION_ENFORCED));
                return;
            }
            if (task.topActivity == null || !"org.waydroid.captionprobe".equals(
                    task.topActivity.getPackageName())) {
                throw new SecurityException("Not a caption probe task");
            }
            WindowContainerTransaction wct = new WindowContainerTransaction();
            switch (args[0]) {
                case "density":
                    wct.setDensityDpi(task.token, Integer.parseInt(args[2]));
                    break;
                case "resize":
                    wct.setBounds(task.token, new Rect(Integer.parseInt(args[2]),
                            Integer.parseInt(args[3]), Integer.parseInt(args[4]),
                            Integer.parseInt(args[5])));
                    break;
                default: throw new IllegalArgumentException(args[0]);
            }
            new WindowOrganizer().applyTransaction(wct);
            System.out.println("Applied " + args[0] + " to probe task " + id);
            return;
        }
        throw new IllegalArgumentException("No task " + id);
    }
}
