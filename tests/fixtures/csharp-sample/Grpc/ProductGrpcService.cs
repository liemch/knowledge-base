using Grpc.Core;
using MyShop.Grpc;

namespace MyShop.Services.Grpc
{
    // gRPC server implementation.
    //
    // Covers five parity-test cases:
    //   1. Standard modifier order + simple return type         -> detected by both paths
    //   2. One-level nested generic (Task<List<…>>)             -> detected by both paths
    //   3. Two-level nested generic (Task<Dictionary<K,List<V>>>) -> detected by both paths
    //   4. Reordered modifiers (override public async)          -> detected by both paths
    //   5. Non-public method                                    -> NOT detected by either path
    //   6. gRPC client call                                     -> stays regex/textual
    public class ProductGrpcService : ProductProto.ProductProtoBase
    {
        // Case 1: standard modifier order, simple generic return type.
        public override async Task<GetProductResponse> GetProduct(
            GetProductRequest request, ServerCallContext context)
        {
            return new GetProductResponse();
        }

        // Case 2: one-level nested generic return type — Task<List<ProductSummary>>.
        public override async Task<List<ProductSummary>> ListProductSummaries(
            ListProductsRequest request, ServerCallContext context)
        {
            return new List<ProductSummary>();
        }

        // Case 3: two-level nested generic — Task<Dictionary<string, List<ProductSummary>>>.
        // The original regex Task<\w+> could not span < so it missed nested generics;
        // both paths must now detect this correctly.
        public override async Task<Dictionary<string, List<ProductSummary>>> GetProductIndex(
            GetProductIndexRequest request, ServerCallContext context)
        {
            return new Dictionary<string, List<ProductSummary>>();
        }

        // Case 4: reordered modifiers (override comes before public) — both paths
        // must detect this via order-independent modifier matching.
        override public async Task<DeleteProductResponse> DeleteProduct(
            DeleteProductRequest request, ServerCallContext context)
        {
            return new DeleteProductResponse();
        }

        // Case 5: NOT public — must NOT appear in the inventory from either path.
        protected override async Task<GetProductResponse> InternalMethod(
            GetProductRequest request, ServerCallContext context)
        {
            return new GetProductResponse();
        }

        // Case 6: gRPC client call — detected by regex/textual path (stays textual).
        public async Task CallOtherService()
        {
            await _client.GetProductAsync(new GetProductRequest());
        }

        private readonly ProductProto.ProductProtoClient _client = null!;
    }
}
