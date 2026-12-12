const config = window.RALLY_FIREBASE_CONFIG || {};
const signInButton = document.getElementById("google-sign-in-btn");
const signOutButton = document.getElementById("google-sign-out-btn");
const status = document.getElementById("auth-status");

async function enableAccounts() {
  if (window.RALLY_RUNTIME?.mode !== "live") {
    status.textContent = "This demo uses sample data. Choose guest mode to explore.";
    return;
  }
  if (!["apiKey", "authDomain", "projectId", "appId"].every((key) => config[key])) {
    status.textContent = "Google sign-in needs Firebase configuration.";
    return;
  }
  if (window.RALLY_RUNTIME.apiOrigin) {
    status.textContent = "Checking account availability… You can explore as a guest now.";
    // Never send a player to Google if the API is still awaiting its private configuration.
    const response = await fetch(window.RALLY_RUNTIME.apiOrigin + "/health", {
      cache: "no-store", signal: AbortSignal.timeout(75000),
    });
    if (!response.ok || (await response.json()).status !== "ok") {
      status.textContent = "Personal profiles are unavailable right now. Guest mode is ready.";
      return;
    }
  }
  const [{ initializeApp }, { getAuth, GoogleAuthProvider, onAuthStateChanged, signInWithPopup, signOut }] =
    await Promise.all([
      import("https://www.gstatic.com/firebasejs/13.4.0/firebase-app.js"),
      import("https://www.gstatic.com/firebasejs/13.4.0/firebase-auth.js"),
    ]);
  const auth = getAuth(initializeApp(config));
  const provider = new GoogleAuthProvider();
  provider.setCustomParameters({ prompt: "select_account" });

  signInButton.addEventListener("click", async () => {
    signInButton.disabled = true;
    if (window.RALLY_AUTH_STATE) {
      window.dispatchEvent(new Event("rally-auth-state"));
      return;
    }
    status.textContent = "Opening Google's secure sign-in…";
    try {
      await signInWithPopup(auth, provider);
    } catch (error) {
      status.textContent = error.code === "auth/popup-closed-by-user"
        ? "Sign-in was cancelled." : "Google sign-in failed. Try again or explore as a guest.";
      signInButton.disabled = false;
    }
  });

  signOutButton.addEventListener("click", async () => {
    try {
      await signOut(auth);
    } catch {
      document.getElementById("auth-account-name").textContent = "Sign-out failed. Please retry.";
    }
  });

  onAuthStateChanged(auth, (user) => {
    // Keep the SDK's rotating ID token out of storage and out of the DOM.
    window.RALLY_AUTH_STATE = user ? {
      accountName: user.displayName || "Google user",
      getToken: () => user.getIdToken(),
    } : null;
    signInButton.disabled = Boolean(user);
    if (!user) signInButton.querySelector("span:last-child").textContent = "Continue with Google";
    status.textContent = user ? "Loading your sports profile…" : "Sign in to use your personal profile.";
    window.dispatchEvent(new Event("rally-auth-state"));
  }, () => {
    status.textContent = "Account verification is unavailable. Please try again.";
  });
}

enableAccounts().catch(() => {
  status.textContent = "Google sign-in is unavailable. You can still explore as a guest.";
});
