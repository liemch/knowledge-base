using MyShop.Models;

namespace MyShop.Services
{
    public interface IProductService
    {
        Task<IEnumerable<Product>> GetAllAsync();
    }

    // A regular application service. Like the model, it carries no scanner
    // markers and must contribute nothing to the inventory.
    public class ProductService : IProductService
    {
        public Task<IEnumerable<Product>> GetAllAsync()
        {
            return Task.FromResult<IEnumerable<Product>>(new List<Product>());
        }
    }
}
