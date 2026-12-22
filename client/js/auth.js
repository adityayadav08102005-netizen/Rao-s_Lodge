const homePage = (role) => (role === "resident" ? "resident.html" : "staff.html");

if (localStorage.getItem("token")) {
  location.href = homePage(localStorage.getItem("role"));
}

$("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const submit = event.target.querySelector("[type=submit]");
  submit.disabled = true;
  showMessage("", false, "login-message");

  try {
    const user = await api("/auth/login", {
      method: "POST",
      body: { phone: $("phone").value.trim(), password: $("password").value },
    });
    localStorage.setItem("token", user.token);
    localStorage.setItem("role", user.role);
    localStorage.setItem("name", user.name);
    location.href = homePage(user.role);
  } catch (error) {
    showMessage(error.message, true, "login-message");
    submit.disabled = false;
  }
});