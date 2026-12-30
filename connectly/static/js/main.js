/**
 * Connectly — Frontend Interactions (Vanilla JavaScript)
 * Features:
 *   - AJAX Like / Unlike toggle with heart animation
 *   - AJAX Follow / Unfollow toggle with live follower count
 *   - AJAX Add & Delete Comments
 *   - Live Image Upload Preview (posts & profile avatar)
 *   - Character counters
 *   - Dropdown menus
 *   - Confirmation modal for destructive actions
 *   - Toast auto-dismiss
 */

(function () {
  "use strict";

  // Helper: read CSRF token from cookie for Django POST requests
  function getCsrfToken() {
    const cookieValue = document.cookie
      .split("; ")
      .find((row) => row.startsWith("csrftoken="));
    if (cookieValue) {
      return decodeURIComponent(cookieValue.split("=")[1]);
    }
    const input = document.querySelector("input[name='csrfmiddlewaretoken']");
    return input ? input.value : "";
  }

  // Helper: show toast notification dynamically
  function showToast(message, type = "info") {
    let stack = document.getElementById("messages-stack");
    if (!stack) {
      stack = document.createElement("div");
      stack.id = "messages-stack";
      stack.className = "messages-stack";
      document.body.appendChild(stack);
    }

    const toast = document.createElement("div");
    toast.className = `toast toast--${type}`;
    toast.innerHTML = `
      <span></span>
      <button type="button" class="toast-close" aria-label="Close">&times;</button>
    `;
    toast.querySelector("span").textContent = message;
    toast.querySelector(".toast-close").addEventListener("click", () => toast.remove());
    stack.appendChild(toast);

    setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transition = "opacity 0.25s ease";
      setTimeout(() => toast.remove(), 260);
    }, 3800);
  }

  // Auto-dismiss server-rendered toast messages
  function initToasts() {
    document.querySelectorAll(".toast").forEach((toast) => {
      const closeBtn = toast.querySelector(".toast-close");
      if (closeBtn) {
        closeBtn.addEventListener("click", () => toast.remove());
      }
      setTimeout(() => {
        toast.style.opacity = "0";
        toast.style.transition = "opacity 0.25s ease";
        setTimeout(() => toast.remove(), 260);
      }, 4500);
    });
  }

  // Dropdown menus (Edit / Delete post)
  function initDropdowns() {
    document.addEventListener("click", (e) => {
      const trigger = e.target.closest(".dropdown-trigger");
      if (trigger) {
        e.stopPropagation();
        const dropdown = trigger.closest(".dropdown");
        document.querySelectorAll(".dropdown.is-open").forEach((open) => {
          if (open !== dropdown) open.classList.remove("is-open");
        });
        dropdown.classList.toggle("is-open");
        return;
      }

      if (!e.target.closest(".dropdown-menu")) {
        document.querySelectorAll(".dropdown.is-open").forEach((open) => {
          open.classList.remove("is-open");
        });
      }
    });
  }

  // Accessible Delete Confirmation Modal
  let pendingDeleteForm = null;

  function initConfirmModal() {
    const backdrop = document.getElementById("confirm-modal");
    if (!backdrop) return;

    const titleEl = document.getElementById("confirm-modal-title");
    const bodyEl = document.getElementById("confirm-modal-body");
    const confirmBtn = document.getElementById("confirm-modal-submit");
    const cancelBtn = document.getElementById("confirm-modal-cancel");

    function closeModal() {
      backdrop.classList.remove("is-open");
      pendingDeleteForm = null;
    }

    document.addEventListener("submit", (e) => {
      const form = e.target.closest("form[data-confirm]");
      if (!form) return;

      if (form.dataset.confirmed === "true") {
        form.dataset.confirmed = "false";
        return;
      }

      e.preventDefault();
      pendingDeleteForm = form;
      titleEl.textContent = form.dataset.confirmTitle || "Confirm action";
      bodyEl.textContent = form.dataset.confirm || "Are you sure you want to continue?";
      backdrop.classList.add("is-open");
    });

    confirmBtn.addEventListener("click", () => {
      if (!pendingDeleteForm) return;
      const formToSubmit = pendingDeleteForm;
      closeModal();

      // If it's a comment delete form, handle via AJAX smoothly
      if (formToSubmit.classList.contains("js-delete-comment-form")) {
        submitCommentDelete(formToSubmit);
        return;
      }

      formToSubmit.dataset.confirmed = "true";
      formToSubmit.submit();
    });

    cancelBtn.addEventListener("click", closeModal);
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) closeModal();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && backdrop.classList.contains("is-open")) {
        closeModal();
      }
    });
  }

  // AJAX Like / Unlike
  function initLikeForms() {
    document.addEventListener("submit", async (e) => {
      const form = e.target.closest(".js-like-form");
      if (!form) return;

      e.preventDefault();
      const btn = form.querySelector(".action-btn--like");
      const countEl = form.querySelector(".js-like-count");
      const postCard = form.closest("[data-post-id]");
      const statLikesEl = postCard ? postCard.querySelector(".js-stat-likes") : null;

      try {
        btn.disabled = true;
        const response = await fetch(form.action, {
          method: "POST",
          headers: {
            "X-CSRFToken": getCsrfToken(),
            "X-Requested-With": "XMLHttpRequest",
          },
        });
        if (!response.ok) throw new Error("Request failed");

        const data = await response.json();
        btn.classList.toggle("is-liked", data.is_liked);
        btn.setAttribute("aria-pressed", data.is_liked ? "true" : "false");
        if (countEl) countEl.textContent = data.likes_count;
        if (statLikesEl) {
          statLikesEl.textContent = `${data.likes_count} ${data.likes_count === 1 ? "like" : "likes"}`;
        }
        if (data.is_liked) {
          btn.classList.remove("pop");
          void btn.offsetWidth;
          btn.classList.add("pop");
        }
      } catch (err) {
        form.submit(); // Fallback to normal POST
      } finally {
        btn.disabled = false;
      }
    });
  }

  // AJAX Follow / Unfollow
  function initFollowForms() {
    document.addEventListener("submit", async (e) => {
      const form = e.target.closest(".js-follow-form");
      if (!form) return;

      e.preventDefault();
      const btn = form.querySelector("button[type='submit']");
      const targetUsername = form.dataset.username;

      try {
        btn.disabled = true;
        const response = await fetch(form.action, {
          method: "POST",
          headers: {
            "X-CSRFToken": getCsrfToken(),
            "X-Requested-With": "XMLHttpRequest",
          },
        });
        if (!response.ok) throw new Error("Request failed");

        const data = await response.json();

        // Sync every follow button on the page for this same user
        document
          .querySelectorAll(`.js-follow-form[data-username="${targetUsername}"] button[type="submit"]`)
          .forEach((b) => {
            b.classList.toggle("is-following", data.is_following);
            b.textContent = data.is_following ? "Following" : "Follow";
            b.setAttribute("aria-pressed", data.is_following ? "true" : "false");
          });

        // Update profile follower counter if present
        const followersCountEl = document.querySelector(
          `[data-followers-for="${targetUsername}"]`
        );
        if (followersCountEl) {
          followersCountEl.textContent = data.followers_count;
        }
      } catch (err) {
        form.submit();
      } finally {
        btn.disabled = false;
      }
    });
  }

  // AJAX Add Comment
  function initCommentForms() {
    document.addEventListener("submit", async (e) => {
      const form = e.target.closest(".js-comment-form");
      if (!form) return;

      e.preventDefault();
      const input = form.querySelector(".comment-input");
      const content = input ? input.value.trim() : "";
      if (!content) {
        input?.focus();
        return;
      }

      const submitBtn = form.querySelector("button[type='submit']");
      const postCard = form.closest("[data-post-id]");
      const list = postCard ? postCard.querySelector(".js-comments-list") : null;
      const statComments = postCard ? postCard.querySelector(".js-stat-comments") : null;
      const btnCommentsCount = postCard ? postCard.querySelector(".js-comment-count") : null;
      const emptyCommentsEl = postCard ? postCard.querySelector(".js-no-comments") : null;

      try {
        if (submitBtn) submitBtn.disabled = true;
        const formData = new FormData(form);
        const response = await fetch(form.action, {
          method: "POST",
          body: formData,
          headers: {
            "X-CSRFToken": getCsrfToken(),
            "X-Requested-With": "XMLHttpRequest",
          },
        });

        const data = await response.json();
        if (!response.ok || data.status !== "ok") {
          showToast(data.error || "Could not post comment.", "error");
          return;
        }

        if (list) {
          if (emptyCommentsEl) emptyCommentsEl.remove();
          list.insertAdjacentHTML("beforeend", data.html);
        }
        if (statComments) {
          statComments.textContent = `${data.comments_count} ${
            data.comments_count === 1 ? "comment" : "comments"
          }`;
        }
        if (btnCommentsCount) {
          btnCommentsCount.textContent = data.comments_count;
        }
        if (input) input.value = "";
        showToast("Comment posted!", "success");
      } catch (err) {
        form.submit();
      } finally {
        if (submitBtn) submitBtn.disabled = false;
      }
    });
  }

  // AJAX Delete Comment
  async function submitCommentDelete(form) {
    const commentEl = form.closest(".comment-item");
    const postCard = form.closest("[data-post-id]");
    const statComments = postCard ? postCard.querySelector(".js-stat-comments") : null;
    const btnCommentsCount = postCard ? postCard.querySelector(".js-comment-count") : null;

    try {
      const response = await fetch(form.action, {
        method: "POST",
        headers: {
          "X-CSRFToken": getCsrfToken(),
          "X-Requested-With": "XMLHttpRequest",
        },
      });
      const data = await response.json();
      if (!response.ok || data.status !== "deleted") {
        showToast(data.error || "Unable to delete comment.", "error");
        return;
      }

      if (commentEl) commentEl.remove();
      if (statComments) {
        statComments.textContent = `${data.comments_count} ${
          data.comments_count === 1 ? "comment" : "comments"
        }`;
      }
      if (btnCommentsCount) {
        btnCommentsCount.textContent = data.comments_count;
      }
      showToast("Comment deleted.", "info");
    } catch (err) {
      form.dataset.confirmed = "true";
      form.submit();
    }
  }

  // Live Image Upload Preview (for posts and profile avatars)
  function initImagePreviews() {
    document.querySelectorAll("input[type='file'][data-preview-target]").forEach((input) => {
      input.addEventListener("change", () => {
        const targetId = input.dataset.previewTarget;
        const container = document.getElementById(targetId);
        const file = input.files && input.files[0];
        if (!file || !container) return;

        // Basic client-side size check (5 MB)
        if (file.size > 5 * 1024 * 1024) {
          showToast("Image must be 5 MB or smaller.", "error");
          input.value = "";
          return;
        }

        const reader = new FileReader();
        reader.onload = (ev) => {
          const img = container.tagName === "IMG" ? container : container.querySelector("img");
          if (img) img.src = ev.target.result;
          container.classList.add("is-visible");
        };
        reader.readAsDataURL(file);
      });
    });

    document.querySelectorAll("[data-clear-input]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const input = document.getElementById(btn.dataset.clearInput);
        const preview = document.getElementById(btn.dataset.clearPreview);
        if (input) input.value = "";
        if (preview) {
          preview.classList.remove("is-visible");
          const img = preview.querySelector("img");
          if (img) img.src = "";
        }
      });
    });
  }

  // Character Counters
  function initCharCounters() {
    document.querySelectorAll("[data-char-counter]").forEach((field) => {
      const counter = document.getElementById(field.dataset.charCounter);
      if (!counter) return;
      const max = field.getAttribute("maxlength") || "";
      const update = () => {
        counter.textContent = max ? `${field.value.length} / ${max}` : `${field.value.length}`;
      };
      field.addEventListener("input", update);
      update();
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initToasts();
    initDropdowns();
    initConfirmModal();
    initLikeForms();
    initFollowForms();
    initCommentForms();
    initImagePreviews();
    initCharCounters();
  });
})();
