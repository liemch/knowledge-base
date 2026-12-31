namespace MyShop.Models
{
    // A plain entity / model. It has no HTTP/worker/permission markers, so the
    // scanner must NOT emit anything for it — it is here to prove the detectors
    // don't produce false positives on ordinary domain types.
    public class Product
    {
        public int Id { get; set; }
        public string Name { get; set; } = string.Empty;
        public decimal Price { get; set; }
    }
}
