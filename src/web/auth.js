import { initializeApp } from "https://www.gstatic.com/firebasejs/13.4.0/firebase-app.js";
import {
  getAuth,
  GoogleAuthProvider,
  onAuthStateChanged,
  signInWithPopup,
  signOut,
} from "https://www.gstatic.com/firebasejs/13.4.0/firebase-auth.js";

const config = window.RALLY_FIREBASE_CONFIG || {};
const signInButton = document.getElementById("google-sign-in-btn");
const signOutButton = document.getElementById("google-sign-out-btn");
const status = document.getElementById("auth-status");

function publishAuthState(user) {
  const accountName = user?.displayName || "Google user";
  window.RALLY_AUTH_STATE = { accountName, signedIn: Boolean(user) };
  window.dispatchEvent(
    new CustomEvent("rally-auth-state", {
      detail: window.RALLY_AUTH_STATE,
    })
  );
  status.textContent = user
    ? `Signed in as ${accountName}. The hosted demo still uses shared sample sports data.`
    : "You are signed out.";
}

if (
  !["apiKey", "authDomain", "projectId", "appId"].every(
    (key) => config[key] && !config[key].startsWith("YOUR_")
  )
) {
  status.textContent =
    "Google sign-in is not configured. Add your Firebase web app settings to src/web/auth-config.js, or continue as a guest.";
} else {
  try {
    const auth = getAuth(initializeApp(config));
    const provider = new GoogleAuthProvider();
    provider.setCustomParameters({ prompt: "select_account" });
    signInButton.disabled = false;

    signInButton.addEventListener("click", async () => {
      signInButton.disabled = true;
      status.textContent = "Opening Google's secure sign-in...";
      try {
        await signInWithPopup(auth, provider);
      } catch (error) {
        status.textContent =
          error.code === "auth/popup-closed-by-user"
            ? "Sign-in was cancelled."
            : `Google sign-in failed: ${error.message}`;
      } finally {
        signInButton.disabled = false;
      }
    });

    signOutButton.addEventListener("click", async () => {
      signOutButton.disabled = true;
      try {
        await signOut(auth);
      } catch (error) {
        status.textContent = `Sign-out failed: ${error.message}`;
      } finally {
        signOutButton.disabled = false;
      }
    });

    onAuthStateChanged(auth, publishAuthState, (error) => {
      status.textContent = `Could not read sign-in status: ${error.message}`;
    });
  } catch (error) {
    status.textContent = `Firebase setup error: ${error.message}`;
  }
}
