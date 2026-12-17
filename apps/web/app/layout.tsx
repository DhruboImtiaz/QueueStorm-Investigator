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
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
