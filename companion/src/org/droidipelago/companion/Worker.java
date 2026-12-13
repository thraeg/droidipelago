package org.droidipelago.companion;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;

/**
 * One background thread belonging to a screen, doing one piece of work at a time in the order asked. Once the screen
 * is gone (close), more work is dropped: a plain executor throws then, which on the main thread ends the app.
 */
final class Worker {
    private final ExecutorService thread = Executors.newSingleThreadExecutor();

    /** Queues the work; false if the worker is closed, and the work will not run. */
    boolean run(Runnable work) {
        try {
            thread.execute(work);
            return true;
        } catch (RejectedExecutionException e) {
            return false;
        }
    }

    /** Interrupts what is running and drops what is waiting. */
    void close() {
        thread.shutdownNow();
    }
}
