// AI-assisted (Claude), checked by me
// The booking page. User data is only ever written with textContent.
const $ = id => document.getElementById(id);

let loggedIn = false;
let selectedHour = null;
let slotRequest = 0;   // ignore answers that arrive after the court or date changed
let quoteRequest = 0;

// AI-assisted (Claude), checked by me
async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, options.body === undefined ? options : {
      ...options,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(options.body)
    });
  } catch {
    throw new Error("Cannot reach the server. Check your connection and try again.");
  }
  let data = null;
  try { data = await response.json(); } catch { /* not JSON */ }
  if (!response.ok || data === null) {
    let text = (data && data.error) || "Server error " + response.status;
    if (data && data.details) {
      text += " – " + Object.entries(data.details).map(([field, why]) => field + ": " + why).join(", ");
    }
    throw Object.assign(new Error(text), { status: response.status });
  }
  return data;
}

function showMessage(text, isError = false) {
  $("message").textContent = text;
  $("message").className = isError ? "error" : "";
}

async function loadCourts() {
  const data = await api("/api/courts");
  $("court-select").replaceChildren(...data.courts.map(court =>
    new Option(`${court.name} – ${formatRupees(court.price_per_hour)}/hour`, court.id)));
}

// AI-assisted (Claude), checked by me
async function loadSlots() {
  const request = ++slotRequest;
  selectedHour = null;
  loadQuote();
  $("slots").textContent = "Loading…";
  try {
    const data = await api(`/api/courts/${$("court-select").value}/slots?date=${encodeURIComponent($("date-input").value)}`);
    if (request !== slotRequest) return;
    $("slots").replaceChildren(...data.slots.map(slotButton));
  } catch (error) {
    if (request !== slotRequest) return;
    $("slots").replaceChildren();
    showMessage(error.message, true);
  }
}

function slotButton({ hour, available }) {
  const button = document.createElement("button");
  button.type = "button";
  button.dataset.hour = hour;
  button.textContent = slotLabel(hour);
  button.className = available ? "available" : "booked";
  button.disabled = !available;
  if (available) button.setAttribute("aria-pressed", "false");
  return button;
}

// AI-assisted (Claude), checked by me
async function loadQuote() {
  const request = ++quoteRequest;
  $("quote").textContent = "";
  if (selectedHour === null) return;
  try {
    const data = await api(buildQuoteUrl($("court-select").value, $("date-input").value,
      selectedHour, $("hours-select").value));
    if (request === quoteRequest) $("quote").textContent = quoteSummary(data);
  } catch (error) {
    if (request === quoteRequest) $("quote").textContent = error.message;
  }
}

// AI-assisted (Claude), checked by me
function bookingItem(booking) {
  const item = document.createElement("li");
  item.dataset.id = booking.id;
  const text = document.createElement("span");
  text.textContent = `#${booking.id} ${booking.court_name}, ${booking.play_date}, ` +
    `${slotLabel(booking.start_hour)} (${booking.hours} h) – ${formatRupees(booking.amount)} – ${booking.status}`;
  item.append(text);
  if (booking.status === "booked") {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "cancel-btn";
    button.textContent = "Cancel";
    button.setAttribute("aria-label", "Cancel booking " + booking.id);
    button.addEventListener("click", () => cancelBooking(booking.id));
    item.append(button);
  }
  return item;
}

async function loadBookings() {
  if (!loggedIn) {
    $("my-bookings").replaceChildren();
    return;
  }
  try {
    const data = await api("/api/bookings/mine");
    $("my-bookings").replaceChildren(...data.bookings.map(bookingItem));
  } catch (error) {
    showMessage(error.message, true);
  }
}

async function cancelBooking(id) {
  try {
    await api(`/api/bookings/${id}/cancel`, { method: "POST" });
    showMessage(`Booking #${id} cancelled`);
  } catch (error) {
    showMessage(error.message, true);
  }
  await Promise.all([loadSlots(), loadBookings()]);
}

function setUser(user) {
  loggedIn = Boolean(user);
  $("user-info").textContent = user ? "Logged in as " + user.name : "You are not logged in.";
  $("logout-btn").hidden = !user;
  $("login-form").hidden = loggedIn;
  $("register-form").hidden = loggedIn;
  loadBookings();
}

// AI-assisted (Claude), checked by me
async function submitAuth(event, path, fields) {
  event.preventDefault();
  const form = event.target;
  const body = Object.fromEntries(Object.entries(fields).map(([key, id]) => [key, $(id).value]));
  try {
    const data = await api(path, { method: "POST", body });
    form.reset();
    showMessage("");
    setUser(data.user);
  } catch (error) {
    showMessage(error.message, true);
  }
}

$("login-form").addEventListener("submit", event =>
  submitAuth(event, "/api/auth/login", { email: "login-email", password: "login-password" }));

$("register-form").addEventListener("submit", event =>
  submitAuth(event, "/api/auth/register", { name: "reg-name", email: "reg-email", password: "reg-password" }));

$("logout-btn").addEventListener("click", async () => {
  try {
    await api("/api/auth/logout", { method: "POST" });
    showMessage("Logged out");
    setUser(null);
  } catch (error) {
    showMessage(error.message, true);
  }
});

// AI-assisted (Claude), checked by me
$("slots").addEventListener("click", event => {
  const button = event.target.closest("button.available");
  if (!button) return;
  for (const other of $("slots").querySelectorAll("button.available")) {
    other.classList.toggle("selected", other === button);
    other.setAttribute("aria-pressed", String(other === button));
  }
  selectedHour = Number(button.dataset.hour);
  loadQuote();
});

// AI-assisted (Claude), checked by me
$("book-btn").addEventListener("click", async () => {
  if (selectedHour === null) {
    showMessage("Choose a free slot first", true);
    return;
  }
  try {
    const booking = await api("/api/bookings", { method: "POST", body: {
      court_id: Number($("court-select").value),
      date: $("date-input").value,
      start_hour: selectedHour,
      hours: Number($("hours-select").value)
    } });
    showMessage(`Booked! Booking #${booking.id} – ${formatRupees(booking.amount)}`);
    await Promise.all([loadSlots(), loadBookings()]);
  } catch (error) {
    showMessage(error.message, true);
  }
});

$("court-select").addEventListener("change", loadSlots);
$("date-input").addEventListener("change", loadSlots);
$("hours-select").addEventListener("change", loadQuote);

async function start() {
  $("date-input").value = todayISO();
  api("/api/auth/me").then(data => setUser(data.user), () => setUser(null));
  try {
    await loadCourts();
    await loadSlots();
  } catch (error) {
    showMessage(error.message, true);
  }
}

start();
