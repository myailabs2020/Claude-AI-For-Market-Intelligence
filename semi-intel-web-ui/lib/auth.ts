import NextAuth from "next-auth";
import Credentials from "next-auth/providers/credentials";
import type { NextAuthConfig } from "next-auth";

export const authConfig = {
  providers: [
    Credentials({
      name: "Enterprise SSO",
      credentials: {
        email: { label: "Email", type: "email" },
        password: { label: "Password", type: "password" },
      },
      async authorize(credentials) {
        // MOCK: In production, verify against LDAP or call your Python Backend
        if (credentials?.email === "analyst@semi-firm.com") {
          return { 
            id: "1", 
            name: "John Analyst", 
            email: "analyst@semi-firm.com", 
            role: "analyst" 
          };
        }
        if (credentials?.email === "admin@semi-firm.com") {
          return { 
            id: "2", 
            name: "Sarah Admin", 
            email: "admin@semi-firm.com", 
            role: "admin" 
          };
        }
        return null;
      },
    }),
  ],
  callbacks: {
    // 1. Add Role to the JWT Token
    async jwt({ token, user }) {
      if (user) {
        token.role = user.role;
      }
      return token;
    },
    // 2. Add Role to the Session (so Client components can see it)
    async session({ session, token }) {
      if (token && session.user) {
        session.user.role = token.role as string;
      }
      return session;
    },
  },
  pages: {
    signIn: '/login', // Custom login page
  },
} satisfies NextAuthConfig;

export const { handlers, auth, signIn, signOut } = NextAuth(authConfig);