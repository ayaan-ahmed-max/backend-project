{
  const form = document.getElementById("register-form");
  const notice = document.getElementById("register-status");
  const submit = form.querySelector('button[type="submit"]');
  const fields = ["username", "email", "password"];
  const emailPattern = /^[^@\s]+@[^@\s]+\.[^@\s]+$/u;

  function showAccount() {
    const signedIn = Boolean(session.read());
    form.hidden = signedIn;
    document.getElementById("register-sign-in").hidden = signedIn;
    document.getElementById("register-signed-in").hidden = !signedIn;
  }

  showAccount();
  window.addEventListener("pageshow", showAccount);
  document.getElementById("register-sign-out").addEventListener("click", () => {
    session.clear();
    showAccount();
    form.elements.namedItem("username").focus();
  });

  function fieldError(field, message) {
    const input = form.elements.namedItem(field);
    if (message) input.setAttribute("aria-invalid", "true");
    else input.removeAttribute("aria-invalid");
    document.getElementById(`${field}-error`).textContent = message;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submit.disabled) return;

    notice.textContent = "";
    fields.forEach((field) => fieldError(field, ""));
    const values = new FormData(form);
    const username = values.get("username").trim();
    const email = values.get("email").trim();
    const password = values.get("password");

    const errors = [
      ["username", !username || [...username].length > 30, "Enter a username of 1–30 characters."],
      ["email", [...email].length > 254 || !emailPattern.test(email), "Enter a valid email address."],
      ["password", [...password].length < 8, "Enter a password with at least 8 characters."]
    ].filter(([, invalid]) => invalid);

    if (errors.length) {
      for (const [field, , message] of errors) fieldError(field, message);
      form.elements.namedItem(errors[0][0]).focus();
      return;
    }

    submit.disabled = true;
    notice.textContent = "Creating your account…";
    try {
      await api.request("/auth/register", { method: "POST", body: { username, email, password } });
      form.reset();
      location.assign("login.html?registered=1");
    } catch (error) {
      if (fields.includes(error.field)) {
        fieldError(error.field, error.message);
        form.elements.namedItem(error.field).focus();
      }
      notice.textContent = fields.includes(error.field) ? "" : error.message;
    } finally {
      submit.disabled = false;
    }
  });
}
