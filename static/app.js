const chatLog = document.getElementById("chatLog");
const form = document.getElementById("chatForm");
const input = document.getElementById("userInput");
const btnSend = document.getElementById("btnSend");
const btnReset = document.getElementById("btnReset");

function appendMessage(role, text) {
  const div = document.createElement("div");
  div.className = "msg " + (role === "user" ? "user" : "bot");
  div.textContent = text;
  chatLog.appendChild(div);
  chatLog.scrollTop = chatLog.scrollHeight;
}

async function sendMessage(text) {
  btnSend.disabled = true;
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || res.statusText);
    }
    const data = await res.json();
    appendMessage("bot", data.message);
  } catch (e) {
    appendMessage("bot", "Sorry, something went wrong. Please try again.");
    console.error(e);
  } finally {
    btnSend.disabled = false;
    input.focus();
  }
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = input.value.trim();
  if (!text) return;
  appendMessage("user", text);
  input.value = "";
  await sendMessage(text);
});

btnReset.addEventListener("click", async () => {
  try {
    await fetch("/api/reset", { method: "POST" });
    chatLog.innerHTML = "";
    appendMessage(
      "bot",
      "Conversation cleared. How can I help you with fees, uniforms, or school information?"
    );
  } catch (e) {
    console.error(e);
  }
});

// Welcome line
appendMessage(
  "bot",
  "Hello — I'm the assistant for Dhamitee Christian School (Matero Branch). Ask me about registration, school fees, uniforms, stationery, canteen, payment methods, or contact details."
);
