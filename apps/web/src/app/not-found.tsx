export default function GlobalNotFound() {
  return (
    <html lang="en" dir="ltr">
      <body
        style={{
          fontFamily: "system-ui, sans-serif",
          display: "grid",
          placeItems: "center",
          minHeight: "100dvh",
          margin: 0,
        }}
      >
        <main style={{ textAlign: "center" }}>
          <h1>404</h1>
          <p>
            <a href="/">Niroo</a>
          </p>
        </main>
      </body>
    </html>
  );
}
