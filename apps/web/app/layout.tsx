import "./globals.css";
export const metadata = {
  title: "QueueStorm | Payment investigations",
  description:
    "Organize support tickets, check payment evidence, and review resolutions.",
};
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        {/* Apply saved display preferences before the first paint. */}
        <script
          dangerouslySetInnerHTML={{
            __html: `try {
          const root = document.documentElement.dataset;
          root.size = localStorage.getItem("qs-size") || "L";
          root.theme = localStorage.getItem("qs-theme") || "system";
        } catch {}`,
          }}
        />
      </head>
      <body>{children}</body>
    </html>
  );
}
