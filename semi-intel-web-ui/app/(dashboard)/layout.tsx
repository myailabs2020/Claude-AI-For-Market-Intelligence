import { auth } from "@/lib/auth";
import Link from "next/link";
import { LayoutDashboard, LogOut } from "lucide-react";

export default async function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const session = await auth();

  return (
    <div className="min-h-screen flex flex-col bg-gray-50">
      {/* Header */}
      <header className="h-16 bg-white border-b border-gray-200 flex items-center justify-between px-6 shadow-sm sticky top-0 z-10">
        <div className="flex items-center gap-2">
          <LayoutDashboard className="w-6 h-6 text-brand-600" />
          <span className="font-bold text-xl text-gray-900">Semi<span className="text-brand-600">Intel</span></span>
        </div>
        
        <div className="flex items-center gap-4">
          <div className="text-sm text-right">
             <p className="font-medium text-gray-900">{session?.user?.name}</p>
             <p className="text-xs text-gray-500 uppercase">{session?.user?.role}</p>
          </div>
          <Link 
            href="/api/auth/signout" 
            className="p-2 text-gray-500 hover:text-red-600 transition-colors"
          >
            <LogOut className="w-5 h-5" />
          </Link>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1">
        {children}
      </main>
    </div>
  );
}