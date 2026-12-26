const toast = document.querySelector("#toast")
let toastTimer
function notify(message) {
  clearTimeout(toastTimer)
  toast.textContent = message
  toast.classList.add("visible")
  toastTimer = setTimeout(() => toast.classList.remove("visible"), 2200)
}

document.querySelectorAll("[data-dialog]").forEach(button => {
  button.onclick = () => document.getElementById(button.dataset.dialog).showModal()
})
document.querySelectorAll("dialog").forEach(dialog => {
  dialog.querySelector("[data-close]").onclick = () => dialog.close()
  dialog.onclick = event => {
    if (event.target !== dialog) return
    const box = dialog.getBoundingClientRect()
    if (event.clientX < box.left || event.clientX > box.right ||
        event.clientY < box.top || event.clientY > box.bottom) dialog.close()
  }
})
document.querySelectorAll("[data-confirm]").forEach(button => {
  button.onclick = () => window.confirm(button.dataset.confirm)
})
document.querySelectorAll("[data-copy]").forEach(button => {
  button.onclick = async () => {
    try {
      await navigator.clipboard.writeText(button.dataset.copy)
      notify("Copied to clipboard")
    } catch {
      window.prompt("Copy this text", button.dataset.copy)
    }
  }
})
document.querySelectorAll("form.bookmark").forEach(form => {
  form.onsubmit = async event => {
    event.preventDefault()
    const button = form.querySelector("button")
    button.disabled = true
    try {
      const response = await fetch(form.action, {
        method: "POST", body: new FormData(form), headers: {Accept: "application/json"}
      })
      if (response.redirected) return location.assign(response.url)
      if (!response.ok) throw Error()
      const {saved} = await response.json()
      button.setAttribute("aria-pressed", String(saved))
      button.setAttribute("aria-label", saved ? "Remove from saved" : "Save story")
      if (location.pathname === "/saved" && !saved) return location.reload()
      notify(saved ? "Story saved" : "Removed from saved stories")
    } catch {
      notify("Couldn’t update saved stories. Try again.")
    } finally {
      button.disabled = false
    }
  }
})
