import axios from "axios";

const baseURL = import.meta.env.VITE_API_BASE_URL;

const api = axios.create({ baseURL });

const ACCESS_KEY = "access_token";
const REFRESH_KEY = "refresh_token";

export function saveTokens({ access_token, refresh_token }) {
  localStorage.setItem(ACCESS_KEY, access_token);
  if (refresh_token) {
    localStorage.setItem(REFRESH_KEY, refresh_token);
  }
}

export function clearTokens() {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

// Attach the access token to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem(ACCESS_KEY);

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }

  return config;
});

// Shared so that several requests failing at once trigger only one refresh
let refreshPromise = null;

async function refreshAccessToken() {
  const refreshToken = localStorage.getItem(REFRESH_KEY);

  if (!refreshToken) {
    throw new Error("No refresh token");
  }

  // Plain axios, not `api`, so this call doesn't go through the interceptors below
  const response = await axios.post(`${baseURL}/auth/refresh`, {
    refresh_token: refreshToken,
  });

  saveTokens(response.data);

  return response.data.access_token;
}

// When the access token has expired, refresh it once and retry the request
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    const isAuthCall = original?.url?.startsWith("/auth/");

    // Only handle 401s, only once per request, and never for login/register
    if (
      error.response?.status !== 401 ||
      !original ||
      original._retry ||
      isAuthCall
    ) {
      return Promise.reject(error);
    }

    original._retry = true;

    try {
      refreshPromise ??= refreshAccessToken().finally(() => {
        refreshPromise = null;
      });

      const newToken = await refreshPromise;
      original.headers.Authorization = `Bearer ${newToken}`;

      return api(original); // retry the original request with the new token
    } catch {
      // Refresh failed (expired or missing): log the user out
      clearTokens();
      window.location.assign("/login");

      return Promise.reject(error);
    }
  },
);

// Turn any API error into a readable message
export function getErrorMessage(error, fallback = "Something went wrong") {
  const detail = error.response?.data?.detail;

  if (typeof detail === "string") return detail;

  if (Array.isArray(detail)) {
    return detail
      .map((item) => item.msg.replace("Value error, ", ""))
      .join(". ");
  }

  return fallback;
}

// Generate and save an AI itinerary
export async function generateItinerary(tripId) {
  const response = await api.post(`/trips/${tripId}/generate-itinerary`);

  return response.data;
}

// Retrieve an existing saved itinerary
export async function getItinerary(tripId) {
  const response = await api.get(`/trips/${tripId}/itinerary`);

  return response.data;
}

export default api;
