{
  const form = document.getElementById("login-form");
  const notice = document.getElementById("login-status");
  const signedIn = document.getElementById("signed-in");
  const submit = form.querySelector('button[type="submit"]');
  const params = new URLSearchParams(location.search);

  function showSession() {
    const account = session.read();
    form.hidden = Boolean(account);
    document.getElementById("login-register").hidden = Boolean(account);
    signedIn.hidden = !account;
    if (account) notice.textContent = "You are signed in.";
    else if (notice.textContent === "You are signed in.") notice.textContent = "";
  }

  if (params.get("registered") === "1") notice.textContent = "Account created. Sign in to continue.";
  if (params.get("required") === "1") notice.textContent = "Sign in to continue.";
  showSession();
  window.addEventListener("pageshow", showSession);

  document.getElementById("login-sign-out").addEventListener("click", () => {
    session.clear();
    showSession();
    notice.textContent = "You have signed out.";
    form.elements.namedItem("email").focus();
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submit.disabled) return;

    const fields = new FormData(form);
    const email = fields.get("email").trim();
    const password = fields.get("password");
    if (!email || !password) {
      notice.textContent = "Enter your email and password.";
      form.elements.namedItem(email ? "password" : "email").focus();
      return;
    }

    submit.disabled = true;
    notice.textContent = "Signing in…";
    try {
      const result = await api.request("/auth/login", { method: "POST", body: { email, password } });
      session.start(result);
      form.reset();
      location.assign("collection.html");
    } catch (error) {
      notice.textContent = error.message;
    } finally {
      submit.disabled = false;
    }
  });
}
