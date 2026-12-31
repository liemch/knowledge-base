using Microsoft.Extensions.Hosting;

namespace MyApp.Workers
{
    public class OrderProcessingWorker : BackgroundService
    {
        // "CronSchedule": "0 */5 * * * *"
        protected override async Task ExecuteAsync(CancellationToken ct) { }
    }
}
