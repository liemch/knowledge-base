using Microsoft.Extensions.Hosting;

namespace MyShop.Workers
{
    // This file contains two worker classes that both extend BackgroundService.
    // Both must surface in the inventory (one Worker record per class).
    // The comment below must NOT trigger a false-positive worker entry.
    //
    // False-positive bait: BackgroundService is a good base class for workers.

    public class ReportingWorker : BackgroundService
    {
        protected override async Task ExecuteAsync(CancellationToken ct) { }
    }

    public class NotificationWorker : BackgroundService
    {
        protected override async Task ExecuteAsync(CancellationToken ct) { }
    }

    // This class mentions BackgroundService only in a comment — must NOT be detected.
    // It does NOT inherit from BackgroundService or IBackgroundJob.
    public class FakeWorker
    {
        // Would extend BackgroundService if it were a real worker.
        public void DoSomething() { }
    }
}
