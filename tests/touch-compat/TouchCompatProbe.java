import java.lang.reflect.Method;

/** Exercises the installed framework policy and real per-package properties. */
public final class TouchCompatProbe {
    private static Method resolve;
    private static int checks;

    private static void check(String pkg, String override, String legacy, boolean expected)
            throws Exception {
        boolean actual = (Boolean) resolve.invoke(null, pkg, override, legacy);
        if (actual != expected) {
            throw new AssertionError(pkg + " override=" + override + " legacy=" + legacy);
        }
        checks++;
    }

    public static void main(String[] args) throws Exception {
        Class<?> compat = Class.forName("com.android.internal.util.WaydroidAppCompat");
        resolve = compat.getDeclaredMethod("resolveMouseAsTouch",
                String.class, String.class, String.class);
        resolve.setAccessible(true);
        check(null, "1", "*", false);
        check("", "1", "*", false);
        check("com.game.fruit", "", "com.game.*", true);
        check("com.game.fruit", "0", "com.game.*", false);
        check("com.game.fruit", "1", "", true);
        check("com.game.fruit", "invalid", "com.game.*", true);
        check("comXgame.fruit", "", "com.game.*", true);
        check("com.game.a", "", "com.game.?", false);
        check("com.game.a", "", "com.game.[ab]", false);
        check("com.game.a", "", "other.app,com.game.*", true);
        check("com.game.a", "", "", false);
        for (int i = 0; i < 100; i++) {
            check("com.example.game" + i, "1", "", true);
            check("com.example.game" + i, "0", "*", false);
        }
        Method enabled = compat.getMethod("isMouseAsTouchEnabled", String.class);
        Class<?> props = Class.forName("android.os.SystemProperties");
        Method get = props.getMethod("get", String.class);
        Method set = props.getMethod("set", String.class, String.class);
        String pkg = "com.example.touchcompatprobe." + "longname".repeat(20);
        String key = "persist.waydroid.fake_touch." + pkg;
        String before = (String) get.invoke(null, key);
        try {
            for (String value : new String[] {"1", "0", "1"}) {
                set.invoke(null, key, value);
                if (!get.invoke(null, key).equals(value)
                        || !enabled.invoke(null, pkg).equals(value.equals("1"))) {
                    throw new AssertionError("Live property failed: " + value);
                }
                checks++;
            }
        } finally {
            set.invoke(null, key, before);
        }
        System.out.println("PASS " + checks + " checks; property key length=" + key.length());
    }
}
