import { NextRequest, NextResponse } from "next/server";
import { requireAdmin } from "@/lib/auth";
import { prisma } from "@/lib/db";

export async function GET() {
  await requireAdmin();
  const users = await prisma.user.findMany();
  return NextResponse.json({ users });
}

export async function POST(request: NextRequest) {
  await requireAdmin();
  const body = await request.json();
  const user = await prisma.user.create({ data: body });
  return NextResponse.json({ user });
}
