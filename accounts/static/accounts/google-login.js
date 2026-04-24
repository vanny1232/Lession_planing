const GOOGLE_CLIENT_ID = JSON.parse(
  document.getElementById("google-client-id").textContent,
);
const GOOGLE_AUTH_URL = JSON.parse(
  document.getElementById("google-auth-url").textContent,
);
const PROFILE_URL = JSON.parse(
  document.getElementById("profile-url").textContent,
);

const badgeElement = document.getElementById("auth-badge");
const messageElement = document.getElementById("auth-message");
const apiOutputElement = document.getElementById("api-output");
const userOutputElement = document.getElementById("user-output");
const profileButton = document.getElementById("profile-button");
const signOutButton = document.getElementById("signout-button");

const ACCESS_TOKEN_KEY = "ai_lesson_access_token";
const REFRESH_TOKEN_KEY = "ai_lesson_refresh_token";

function setBadge(label) {
  badgeElement.textContent = label;
}

function setMessage(message) {
  messageElement.textContent = message;
}

function setApiOutput(payload) {
  apiOutputElement.textContent =
    typeof payload === "string" ? payload : JSON.stringify(payload, null, 2);
}

function setUserOutput(payload) {
  userOutputElement.textContent =
    typeof payload === "string" ? payload : JSON.stringify(payload, null, 2);
}

function getAccessToken() {
  return localStorage.getItem(ACCESS_TOKEN_KEY) || "";
}

function storeTokens(payload) {
  localStorage.setItem(ACCESS_TOKEN_KEY, payload.access || "");
  localStorage.setItem(REFRESH_TOKEN_KEY, payload.refresh || "");
}

function clearTokens() {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
}

function updateSignedOutState() {
  setBadge("Signed out");
  setMessage("Not signed in yet.");
  setUserOutput("No user data yet.");
}

function updateSignedInState(payload) {
  const createdLabel = payload.created ? "New teacher account created." : "Welcome back.";
  setBadge(payload.created ? "Account created" : "Signed in");
  setMessage(`${createdLabel} JWT tokens are stored in localStorage for this browser.`);
  setUserOutput(payload.user || "No user payload returned.");
}

async function handleCredentialResponse(response) {
  setBadge("Signing in");
  setMessage("Sending the Google ID token to your Django API...");

  try {
    const apiResponse = await fetch(GOOGLE_AUTH_URL, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ id_token: response.credential }),
    });
    const payload = await apiResponse.json();

    if (!apiResponse.ok) {
      throw new Error(payload.detail || "Google sign-in failed.");
    }

    storeTokens(payload);
    updateSignedInState(payload);
    setApiOutput(payload);
  } catch (error) {
    setBadge("Error");
    setMessage(error.message || "Google sign-in failed.");
    setApiOutput({
      error: error.message || "Google sign-in failed.",
    });
  }
}

async function loadProfile() {
  const accessToken = getAccessToken();

  if (!accessToken) {
    setBadge("Missing token");
    setMessage("Sign in first so the page can call the protected profile endpoint.");
    return;
  }

  setBadge("Loading");
  setMessage("Requesting your profile from the API...");

  try {
    const response = await fetch(PROFILE_URL, {
      headers: {
        Authorization: `Bearer ${accessToken}`,
      },
    });
    const payload = await response.json();

    if (!response.ok) {
      throw new Error(payload.detail || "Could not load the profile.");
    }

    setBadge("Profile loaded");
    setMessage("Protected API call succeeded.");
    setUserOutput(payload);
    setApiOutput(payload);
  } catch (error) {
    setBadge("Profile error");
    setMessage(error.message || "Could not load the profile.");
    setApiOutput({
      error: error.message || "Could not load the profile.",
    });
  }
}

function signOut() {
  clearTokens();
  if (window.google?.accounts?.id) {
    window.google.accounts.id.disableAutoSelect();
  }
  updateSignedOutState();
  setApiOutput("Local tokens cleared. Google auto-select disabled for the next sign-in.");
}

function renderGoogleButton() {
  if (!GOOGLE_CLIENT_ID) {
    setBadge("Config required");
    setMessage(
      "Set GOOGLE_WEB_CLIENT_ID in .env so the browser can initialize Google Sign-In.",
    );
    setApiOutput({
      error: "Missing GOOGLE_WEB_CLIENT_ID configuration.",
    });
    return;
  }

  if (!window.google?.accounts?.id) {
    setBadge("Library error");
    setMessage("Google Sign-In could not load. Refresh the page and try again.");
    setApiOutput({
      error: "Google Identity Services library did not load.",
    });
    return;
  }

  window.google.accounts.id.initialize({
    client_id: GOOGLE_CLIENT_ID,
    callback: handleCredentialResponse,
  });

  window.google.accounts.id.renderButton(
    document.getElementById("google-signin-button"),
    {
      type: "standard",
      theme: "outline",
      text: "sign_in_with",
      shape: "pill",
      size: "large",
      width: 320,
    },
  );

  setBadge("Ready");
  setMessage("Choose a Google account to sign in or create a teacher account.");
}

function waitForGoogleIdentityServices(attempt = 0) {
  if (window.google?.accounts?.id) {
    renderGoogleButton();
    return;
  }

  if (attempt >= 30) {
    renderGoogleButton();
    return;
  }

  window.setTimeout(() => waitForGoogleIdentityServices(attempt + 1), 150);
}

profileButton.addEventListener("click", loadProfile);
signOutButton.addEventListener("click", signOut);

document.addEventListener("DOMContentLoaded", () => {
  updateSignedOutState();
  waitForGoogleIdentityServices();

  if (getAccessToken()) {
    setBadge("Token found");
    setMessage("A stored access token was found. You can load the profile now.");
  }
});
