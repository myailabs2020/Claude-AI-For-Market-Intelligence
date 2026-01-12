import { auth } from "@/lib/auth"
import { NextResponse } from "next/server"

export default auth((req) => {
  const isLoggedIn = !!req.auth;
  const role = req.auth?.user?.role;
  const isOnDashboard = req.nextUrl.pathname.startsWith('/chat');
  const isOnAdmin = req.nextUrl.pathname.startsWith('/admin');

  // 1. Redirect unauthenticated users to Login
  if (isOnDashboard && !isLoggedIn) {
    return NextResponse.redirect(new URL('/api/auth/signin', req.nextUrl));
  }

  // 2. Protect Admin Routes
  if (isOnAdmin && role !== 'admin') {
    return NextResponse.rewrite(new URL('/403', req.nextUrl)); // Unauthorized
  }

  return NextResponse.next();
})

// Matcher: Don't run on static files or images
export const config = {
  matcher: ['/((?!api|_next/static|_next/image|favicon.ico).*)'],
}