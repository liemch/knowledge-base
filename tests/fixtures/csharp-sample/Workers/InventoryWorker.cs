using Microsoft.Extensions.Hosting;

namespace MyShop.Workers
{
    // A BackgroundService → must surface as a Worker, with the cron schedule
    // harvested from the config-shaped string literal below.
    public class InventoryReconcileWorker : BackgroundService
    {
        // "CronSchedule": "0 0 * * * *"
        protected override async Task ExecuteAsync(CancellationToken ct) { }
    }
}
