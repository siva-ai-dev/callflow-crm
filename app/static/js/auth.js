// Login and registration pages.
if (Auth.token) location.href = "/dashboard";

const errorEl = document.getElementById("error");

document.getElementById("login-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  errorEl.textContent = "";
  try {
    Auth.save(await api("/api/auth/login", { method: "POST", form: formData(e.target) }));
    location.href = "/dashboard";
  } catch (err) {
    errorEl.textContent = err.message;
  }
});

document.getElementById("register-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  errorEl.textContent = "";
  try {
    Auth.save(await api("/api/auth/register", { method: "POST", body: formData(e.target) }));
    location.href = "/dashboard";
  } catch (err) {
    errorEl.textContent = err.message;
  }
});
