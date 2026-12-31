// Flutter route table — central routing declarations.
// The scanner's FL_ROUTE_CONST_RE expects exactly:
//   static const String <name> = "<path>"
class Routes {
  static const String home = "/";
  static const String products = "/products";
  static const String orders = "/orders";
  static const String profile = "/profile";
}

Route onGenerateRoute(RouteSettings settings) {
  switch (settings.name) {
    case home:
      return MaterialPageRoute(builder: (_) => const HomeScreen());
    case products:
      return MaterialPageRoute(builder: (_) => ProductsScreen());
    case orders:
      return MaterialPageRoute(builder: (_) => OrdersScreen());
    case profile:
      return MaterialPageRoute(builder: (_) => ProfileScreen());
    default:
      return MaterialPageRoute(builder: (_) => NotFoundScreen());
  }
}
