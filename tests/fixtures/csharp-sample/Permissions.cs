namespace MyShop
{
    // Dotted string-literal permission constants — harvested textually by both
    // the AST and regex C# paths (kept textual on purpose; see csharp_ast docstring).
    public static class ProductPermissions
    {
        // PermissionDefinitionProvider
        public const string View = "Products.View";
        public const string Create = "Products.Create";
        public const string Delete = "Products.Delete";
    }
}
