import { NextRequest, NextResponse } from "next/server";
import { requireAdmin } from "@/lib/auth";
import { prisma } from "@/lib/db";

type Params = { params: Promise<{ id: string }> };

export async function PATCH(request: NextRequest, { params }: Params) {
  await requireAdmin();
  const { id } = await params;
  const body = await request.json();
  const user = await prisma.user.update({ where: { id }, data: body });
  return NextResponse.json({ user });
}

export async function DELETE(request: NextRequest, { params }: Params) {
  await requireAdmin();
  const { id } = await params;
  await prisma.user.delete({ where: { id } });
  return NextResponse.json({ ok: true });
}
