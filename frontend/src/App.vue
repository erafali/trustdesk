
<script>
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

export default {
  name: "App",

  data() {
    return {
      currentView: "chat",

      // Employee chat
      question: "",
      messages: [],
      loading: false,
      error: null,

      // Admin dashboard
      adminKey: "",
      adminToken: "",
      adminAuthenticated: false,
      adminLoading: false,
      adminError: null,
      tickets: [],
      resolvingTicketId: null
    };
  },

  computed: {
    openTickets() {
      return this.tickets.filter(
        ticket => ticket.status === "Open"
      ).length;
    },

    resolvedTickets() {
      return this.tickets.filter(
        ticket => ticket.status === "Resolved"
      ).length;
    }
  },

  methods: {
    async sendMessage() {
      const question = this.question.trim();

      if (!question || this.loading) {
        return;
      }

      this.messages.push({
        role: "employee",
        text: question
      });

      this.question = "";
      this.loading = true;
      this.error = null;

      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 120000);

      try {
        const response = await fetch(
          `${API_BASE_URL}/chat`,
          {
            method: "POST",
            headers: {
              "Content-Type": "application/json"
            },
            body: JSON.stringify({ question }),
            signal: controller.signal
          }
        );

        if (!response.ok) {
          let message = "TrustDesk could not process your request.";
          try {
            const errorBody = await response.json();
            if (typeof errorBody.detail === "string") {
              message = errorBody.detail;
            }
          } catch {
            // Keep the safe fallback message for non-JSON responses.
          }
          throw new Error(message);
        }

        const result = await response.json();

        this.messages.push({
          role: "assistant",
          ...result
        });

      } catch (err) {
        if (err.name === "AbortError") {
          this.error = "TrustDesk took too long to respond. Please try again.";
        } else if (err instanceof TypeError) {
          this.error = "Could not connect to TrustDesk. Please try again.";
        } else {
          this.error = err.message || "Unable to get a response from TrustDesk.";
        }
        this.question = question;

      } finally {
        clearTimeout(timeoutId);
        this.loading = false;
      }
    },

    async loginAdmin() {
      if (!this.adminKey.trim() || this.adminLoading) {
        return;
      }

      this.adminLoading = true;
      this.adminError = null;

      try {
        const response = await fetch(
          `${API_BASE_URL}/admin/tickets`,
          {
            headers: {
              Authorization: `Bearer ${this.adminKey}`
            }
          }
        );

        if (!response.ok) {
          const result = await response.json();

          throw new Error(
            result.detail || "Admin login failed."
          );
        }

        const result = await response.json();

        this.adminToken = this.adminKey;
        this.adminKey = "";
        this.tickets = result.tickets;
        this.adminAuthenticated = true;

      } catch (err) {
        this.adminError = err.message;

      } finally {
        this.adminLoading = false;
      }
    },

    async loadTickets() {
      this.adminLoading = true;
      this.adminError = null;

      try {
        const response = await fetch(
          `${API_BASE_URL}/admin/tickets`,
          {
            headers: {
              Authorization: `Bearer ${this.adminToken}`
            }
          }
        );

        if (!response.ok) {
          throw new Error("Unable to retrieve tickets.");
        }

        const result = await response.json();
        this.tickets = result.tickets;

      } catch (err) {
        this.adminError = err.message;

      } finally {
        this.adminLoading = false;
      }
    },

    async resolveTicket(ticketId) {
      if (this.resolvingTicketId) {
        return;
      }

      this.resolvingTicketId = ticketId;
      this.adminError = null;

      try {
        const response = await fetch(
          `${API_BASE_URL}/admin/tickets/${ticketId}/resolve`,
          {
            method: "PATCH",
            headers: {
              Authorization: `Bearer ${this.adminToken}`
            }
          }
        );

        if (!response.ok) {
          throw new Error("Unable to resolve this ticket.");
        }

        const result = await response.json();

        const index = this.tickets.findIndex(
          ticket => ticket.ticket_id === ticketId
        );

        if (index !== -1) {
          this.tickets.splice(index, 1, result.ticket);
        }

      } catch (err) {
        this.adminError = err.message;

      } finally {
        this.resolvingTicketId = null;
      }
    },

    logoutAdmin() {
      this.adminToken = "";
      this.adminKey = "";
      this.adminAuthenticated = false;
      this.tickets = [];
      this.adminError = null;
      this.currentView = "chat";
    },

    formatDate(value) {
      if (!value) {
        return "Not available";
      }

      return new Date(value).toLocaleString();
    }
  }
};
</script>

<template>
  <div class="app-layout">

    <!-- Sidebar -->
    <aside class="sidebar">

      <div class="brand">
        <div class="brand-icon">T</div>

        <div>
          <h2>TrustDesk</h2>
          <p>Northwind Logistics</p>
        </div>
      </div>

      <div class="sidebar-section">
        <p class="section-label">WORKSPACE</p>

        <div
          class="nav-item"
          :class="{ active: currentView === 'chat' }"
          @click="currentView = 'chat'"
        >
          💬 Employee Support
        </div>

        <div
          class="nav-item"
          :class="{ active: currentView === 'admin' }"
          @click="currentView = 'admin'"
        >
          🎫 Admin Dashboard
        </div>
      </div>

      <div class="sidebar-footer">
        <div class="status-dot"></div>
        Support system online
      </div>

    </aside>

    <!-- Main content -->
    <main class="main-content">

      <!-- Employee topbar -->
      <header class="topbar">
        <div>
          <h3>
            {{ currentView === "chat"
              ? "Employee Help Desk"
              : "Admin Dashboard"
            }}
          </h3>

          <p>
            {{ currentView === "chat"
              ? "Internal company assistance"
              : "Manage employee support tickets"
            }}
          </p>
        </div>

        <div class="employee-label">
          {{ currentView === "chat"
            ? "Employee Portal"
            : "Admin Portal"
          }}
        </div>
      </header>

      <!-- Employee chat -->
      <section
        v-if="currentView === 'chat'"
        class="chat-container"
      >

        <div
          class="welcome"
          v-if="messages.length === 0"
        >
          <div class="welcome-icon">✦</div>

          <h1>How can we help you today?</h1>

          <p>
            Ask a question about company policies, HR, IT,
            leave, travel or workplace procedures.
          </p>

          <div class="example-questions">

            <button
              @click="question = 'How many annual leaves do I get?'"
            >
              How many annual leaves do I get?
            </button>

            <button
              @click="question = 'What is the work from home policy?'"
            >
              What is the work from home policy?
            </button>

            <button
              @click="question = 'What are the password requirements?'"
            >
              What are the password requirements?
            </button>

          </div>
        </div>

        <div class="messages">

          <div
            v-for="(message, index) in messages"
            :key="index"
            :class="['message-row', message.role]"
          >

            <div class="message-avatar">
              {{ message.role === "employee" ? "E" : "T" }}
            </div>

            <div class="message-content">

              <p class="message-author">
                {{ message.role === "employee"
                  ? "You"
                  : "TrustDesk AI"
                }}
              </p>

              <div class="message-bubble">
                {{ message.text || message.answer }}
              </div>

              <div
                v-if="message.role === 'assistant' && message.confidence"
                class="answer-details"
              >

                <span class="confidence">
                  Confidence: {{ message.confidence }}
                </span>

                <p v-if="message.reason">
                  {{ message.reason }}
                </p>

                <div
                  v-if="message.sources?.length"
                  class="sources"
                >
                  <strong>Sources</strong>

                  <div
                    v-for="(source, sourceIndex) in message.sources"
                    :key="sourceIndex"
                    class="source-item"
                  >
                    📄 {{ source.title }}
                    <span v-if="source.section">
                      — {{ source.section }}
                    </span>
                  </div>
                </div>

                <div
                  v-if="message.ticket_required"
                  class="ticket-notice"
                >
                  🎫 A support ticket has been created.

                  <span v-if="message.ticket_id">
                    Ticket ID: {{ message.ticket_id }}
                  </span>
                </div>

              </div>

            </div>
          </div>

          <div v-if="loading" class="loading-message">
            <div class="message-avatar">T</div>
            TrustDesk is searching company documents...
          </div>

        </div>

        <p v-if="error" class="error-message">
          {{ error }}
        </p>

        <form
          class="chat-input-area"
          @submit.prevent="sendMessage"
        >
          <input
            v-model="question"
            type="text"
            placeholder="Ask your company-related question..."
            :disabled="loading"
            maxlength="1000"
          />

          <button
            type="submit"
            :disabled="loading || !question.trim()"
          >
            {{ loading ? "Sending..." : "Send ↑" }}
          </button>
        </form>

        <p class="disclaimer">
          TrustDesk answers using available company documents.
          Important decisions should be confirmed with the relevant team.
        </p>

      </section>

      <!-- Admin dashboard -->
      <section
        v-else
        class="admin-container"
      >

        <!-- Admin login -->
        <div
          v-if="!adminAuthenticated"
          class="login-card"
        >
          <div class="welcome-icon">🔐</div>

          <h1>Admin Login</h1>

          <p>
            Enter your administrator API key to access support tickets.
          </p>

          <form @submit.prevent="loginAdmin">

            <label for="admin-key">
              Admin API Key
            </label>

            <input
              id="admin-key"
              v-model="adminKey"
              type="password"
              placeholder="Enter admin API key"
              autocomplete="off"
              required
            />

            <button
              type="submit"
              :disabled="adminLoading || !adminKey.trim()"
            >
              {{ adminLoading ? "Authenticating..." : "Login" }}
            </button>

          </form>

          <p v-if="adminError" class="error-message">
            {{ adminError }}
          </p>
        </div>

        <!-- Authenticated dashboard -->
        <div v-else>

          <div class="dashboard-heading">
            <div>
              <h1>Support Tickets</h1>
              <p>Monitor and manage employee requests.</p>
            </div>

            <div class="admin-actions">
              <button
                class="refresh-button"
                @click="loadTickets"
                :disabled="adminLoading"
              >
                ↻ Refresh
              </button>

              <button
                class="logout-button"
                @click="logoutAdmin"
              >
                Logout
              </button>
            </div>
          </div>

          <!-- Ticket statistics -->
          <div class="stats-grid">

            <div class="stat-card">
              <p>Total Tickets</p>
              <h2>{{ tickets.length }}</h2>
            </div>

            <div class="stat-card">
              <p>Open Tickets</p>
              <h2>{{ openTickets }}</h2>
            </div>

            <div class="stat-card">
              <p>Resolved Tickets</p>
              <h2>{{ resolvedTickets }}</h2>
            </div>

          </div>

          <p v-if="adminError" class="error-message">
            {{ adminError }}
          </p>

          <div v-if="adminLoading" class="empty-state">
            Loading tickets...
          </div>

          <div
            v-else-if="tickets.length === 0"
            class="empty-state"
          >
            <div class="welcome-icon">🎫</div>
            <h3>No support tickets yet</h3>
            <p>Tickets raised by employees will appear here.</p>
          </div>

          <!-- Ticket list -->
          <div v-else class="ticket-list">

            <article
              v-for="ticket in tickets"
              :key="ticket.ticket_id"
              class="admin-ticket"
            >

              <div class="ticket-header">

                <div>
                  <strong>{{ ticket.ticket_id }}</strong>

                  <p class="ticket-date">
                    {{ formatDate(ticket.created_at) }}
                  </p>
                </div>

                <span
                  class="ticket-status"
                  :class="ticket.status.toLowerCase()"
                >
                  {{ ticket.status }}
                </span>

              </div>

              <div class="ticket-body">

                <h4>Employee Question</h4>
                <p>{{ ticket.question }}</p>

                <h4>Reason for Escalation</h4>
                <p>{{ ticket.reason }}</p>

              </div>

              <div class="ticket-footer">

                <button
                  v-if="ticket.status === 'Open'"
                  class="resolve-button"
                  @click="resolveTicket(ticket.ticket_id)"
                  :disabled="resolvingTicketId !== null"
                >
                  {{
                    resolvingTicketId === ticket.ticket_id
                      ? "Resolving..."
                      : "Mark as Resolved"
                  }}
                </button>

                <span
                  v-else
                  class="resolved-label"
                >
                  ✓ Ticket resolved
                </span>

              </div>

            </article>

          </div>

        </div>

      </section>

    </main>
  </div>
</template>

<style>
* {
  box-sizing: border-box;
}

body {
  margin: 0;
  font-family: Arial, sans-serif;
  background: #f6f7fb;
  color: #202b3c;
}

.app-layout {
  display: flex;
  min-height: 100vh;
}

.sidebar {
  width: 250px;
  flex-shrink: 0;
  background: #17243a;
  color: white;
  padding: 28px 18px;
  display: flex;
  flex-direction: column;
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 65px;
}

.brand-icon {
  background: #4779df;
  border-radius: 10px;
  width: 40px;
  height: 40px;
  display: grid;
  place-items: center;
  font-size: 22px;
  font-weight: bold;
}

.brand h2 {
  margin: 0;
  font-size: 19px;
}

.brand p {
  margin: 5px 0 0;
  font-size: 11px;
  color: #aebbd0;
}

.section-label {
  color: #91a0b7;
  font-size: 11px;
  letter-spacing: 1px;
  margin-bottom: 15px;
}

.nav-item {
  padding: 13px;
  border-radius: 8px;
  margin-bottom: 8px;
  color: #cbd5e1;
  font-size: 14px;
  cursor: pointer;
}

.nav-item:hover {
  background: #263b59;
}

.nav-item.active {
  background: #30476a;
  color: white;
}

.sidebar-footer {
  margin-top: auto;
  font-size: 12px;
  color: #cbd5e1;
  display: flex;
  align-items: center;
  gap: 9px;
}

.status-dot {
  width: 8px;
  height: 8px;
  background: #37cf91;
  border-radius: 50%;
}

.main-content {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.topbar {
  background: white;
  padding: 20px 35px;
  border-bottom: 1px solid #e8ebf0;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.topbar h3 {
  margin: 0;
  font-size: 17px;
}

.topbar p {
  margin: 5px 0 0;
  font-size: 12px;
  color: #788397;
}

.employee-label {
  background: #edf3ff;
  color: #3768c8;
  padding: 9px 14px;
  border-radius: 20px;
  font-size: 12px;
}

.chat-container {
  width: 100%;
  max-width: 900px;
  margin: auto;
  padding: 35px 25px;
  display: flex;
  flex-direction: column;
  min-height: 80vh;
}

.welcome {
  text-align: center;
  margin: auto 0 35px;
}

.welcome-icon {
  font-size: 38px;
  color: #4779df;
}

.welcome h1 {
  font-size: 27px;
  margin-bottom: 10px;
}

.welcome p {
  color: #788397;
  font-size: 14px;
}

.example-questions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
  margin-top: 25px;
}

.example-questions button {
  padding: 12px;
  background: white;
  border: 1px solid #dfe4ec;
  border-radius: 8px;
  cursor: pointer;
  color: #33445e;
}

.messages {
  flex: 1;
  overflow-y: auto;
}

.message-row {
  display: flex;
  gap: 12px;
  margin: 25px 0;
}

.message-row.employee {
  flex-direction: row-reverse;
}

.message-avatar {
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  background: #4779df;
  color: white;
  border-radius: 50%;
  display: grid;
  place-items: center;
  font-weight: bold;
}

.employee .message-avatar {
  background: #64748b;
}

.message-content {
  max-width: 75%;
}

.message-author {
  font-size: 12px;
  color: #788397;
}

.message-bubble {
  background: white;
  padding: 15px;
  border: 1px solid #e5e9f0;
  border-radius: 10px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.employee .message-bubble {
  background: #eaf1ff;
}

.answer-details {
  margin-top: 12px;
  font-size: 12px;
  color: #657187;
}

.confidence {
  color: #3768c8;
  font-weight: bold;
}

.sources {
  margin-top: 12px;
}

.source-item {
  margin-top: 7px;
}

.ticket-notice {
  margin-top: 12px;
  padding: 12px;
  background: #fff5e5;
  color: #94600c;
  border-radius: 8px;
}

.ticket-notice span {
  display: block;
  margin-top: 5px;
}

.loading-message {
  display: flex;
  align-items: center;
  gap: 12px;
  color: #788397;
  font-size: 13px;
}

.chat-input-area {
  display: flex;
  gap: 10px;
  background: white;
  border: 1px solid #dfe4ec;
  padding: 10px;
  border-radius: 12px;
  margin-top: 20px;
}

.chat-input-area input {
  flex: 1;
  border: none;
  outline: none;
  padding: 12px;
  font-size: 14px;
  min-width: 0;
}

.chat-input-area button,
.login-card button {
  background: #3768c8;
  color: white;
  border: none;
  border-radius: 8px;
  padding: 12px 22px;
  cursor: pointer;
}

.chat-input-area button:disabled,
.login-card button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.disclaimer {
  text-align: center;
  color: #929bad;
  font-size: 11px;
  margin-top: 15px;
}

.error-message {
  color: #c0392b;
  font-size: 13px;
  margin-top: 15px;
}

/* Admin dashboard */

.admin-container {
  width: 100%;
  max-width: 1050px;
  margin: 0 auto;
  padding: 35px;
}

.login-card {
  background: white;
  border: 1px solid #e5e9f0;
  border-radius: 12px;
  padding: 35px;
  max-width: 430px;
  margin: 80px auto;
  text-align: center;
}

.login-card h1 {
  font-size: 24px;
}

.login-card p {
  color: #788397;
  font-size: 13px;
  line-height: 1.5;
}

.login-card form {
  display: flex;
  flex-direction: column;
  text-align: left;
  gap: 12px;
  margin-top: 25px;
}

.login-card label {
  font-size: 13px;
  font-weight: bold;
}

.login-card input {
  width: 100%;
  padding: 13px;
  border: 1px solid #dfe4ec;
  border-radius: 8px;
  font-size: 14px;
}

.dashboard-heading {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 15px;
  margin-bottom: 25px;
}

.dashboard-heading h1 {
  margin: 0;
  font-size: 25px;
}

.dashboard-heading p {
  color: #788397;
  font-size: 13px;
}

.admin-actions {
  display: flex;
  gap: 10px;
}

.refresh-button,
.logout-button {
  padding: 10px 15px;
  border-radius: 8px;
  cursor: pointer;
  border: 1px solid #dfe4ec;
  background: white;
  color: #33445e;
}

.logout-button {
  background: #fff1f0;
  border-color: #f5d2cf;
  color: #b33a32;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 15px;
  margin-bottom: 30px;
}

.stat-card {
  background: white;
  border: 1px solid #e5e9f0;
  border-radius: 10px;
  padding: 20px;
}

.stat-card p {
  color: #788397;
  font-size: 13px;
  margin: 0;
}

.stat-card h2 {
  margin: 12px 0 0;
  font-size: 27px;
}

.ticket-list {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.admin-ticket {
  background: white;
  border: 1px solid #e5e9f0;
  border-radius: 10px;
  padding: 20px;
}

.ticket-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding-bottom: 15px;
  border-bottom: 1px solid #edf0f4;
}

.ticket-header strong {
  font-size: 14px;
}

.ticket-date {
  color: #788397;
  font-size: 11px;
  margin: 6px 0 0;
}

.ticket-status {
  font-size: 11px;
  font-weight: bold;
  padding: 7px 12px;
  border-radius: 20px;
}

.ticket-status.open {
  background: #fff3df;
  color: #94600c;
}

.ticket-status.resolved {
  background: #e4f7ed;
  color: #218653;
}

.ticket-body {
  padding: 10px 0;
}

.ticket-body h4 {
  font-size: 12px;
  color: #788397;
  margin: 13px 0 6px;
}

.ticket-body p {
  font-size: 14px;
  line-height: 1.5;
  margin: 0;
  white-space: pre-wrap;
}

.ticket-footer {
  display: flex;
  justify-content: flex-end;
  padding-top: 12px;
  border-top: 1px solid #edf0f4;
}

.resolve-button {
  background: #3768c8;
  color: white;
  border: none;
  border-radius: 8px;
  padding: 10px 15px;
  cursor: pointer;
}

.resolve-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.resolved-label {
  color: #218653;
  font-size: 13px;
  font-weight: bold;
}

.empty-state {
  text-align: center;
  background: white;
  border: 1px solid #e5e9f0;
  border-radius: 10px;
  padding: 45px 20px;
  color: #788397;
}

.empty-state h3 {
  color: #202b3c;
}

@media (max-width: 750px) {
  .sidebar {
    width: 190px;
    padding: 20px 12px;
  }

  .admin-container {
    padding: 20px;
  }

  .stats-grid {
    grid-template-columns: 1fr;
  }

  .dashboard-heading {
    align-items: flex-start;
    flex-direction: column;
  }
}

@media (max-width: 650px) {
  .sidebar {
    display: none;
  }

  .topbar {
    padding: 18px;
  }

  .welcome h1 {
    font-size: 22px;
  }

  .message-content {
    max-width: 85%;
  }

  .admin-container {
    padding: 15px;
  }

  .login-card {
    margin: 40px auto;
    padding: 25px;
  }
}
</style>
