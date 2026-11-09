public class UnwindSigquitProbe {
    public static void main(String[] args) throws Exception {
        int pid = android.os.Process.myPid();
        System.out.println("UNWIND_PROBE_READY pid=" + pid);
        for (int i = 0; i < 3; ++i) {
            android.os.Process.sendSignal(pid, 3);
            Thread.sleep(3000);
            System.out.println("UNWIND_PROBE_ALIVE " + i);
        }
        System.out.println("UNWIND_PROBE_PASS");
    }
}
