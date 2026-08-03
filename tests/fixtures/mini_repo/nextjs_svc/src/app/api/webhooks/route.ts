import { NextResponse } from "next/server";

// Arrow-function form — NOT matched by NEXT_ROUTE_HANDLER_RE (documented
// known limitation). This fixture proves the detector stays silent here
// rather than guessing.
export const POST = async () => {
  return NextResponse.json({ received: true });
};
