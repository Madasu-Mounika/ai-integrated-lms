export default function StatusAlert({ type = "info", message }) {
  if (!message) return null;

  const variantClass =
    type === "error"
      ? "alert alert-error"
      : type === "success"
      ? "alert alert-success"
      : "alert alert-info";

  return (
    <div className={variantClass} role="alert">
      {message}
    </div>
  );
}
