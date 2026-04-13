const form = document.getElementById("upload-form");
const fileInput = document.getElementById("csv-file");
const projectNameInput = document.getElementById("project-name");
const clubProfileInput = document.getElementById("club-profile");
const submitBtn = document.getElementById("submit-btn");
const statusNode = document.getElementById("status");

const clubPreview = document.getElementById("club-preview");
const clubLogos = document.getElementById("club-logos");
const clubTitle = document.getElementById("club-title");
const clubSecretary = document.getElementById("club-secretary");
const clubRepresentative = document.getElementById("club-representative");

let profiles = [];

function setStatus(message, type = "") {
  statusNode.className = `status ${type}`.trim();
  statusNode.textContent = message;
}

function resolveLogoPath(rawPath) {
  const text = String(rawPath || "").trim();
  if (!text) {
    return "";
  }

  if (text.startsWith("http://") || text.startsWith("https://") || text.startsWith("/")) {
    return text;
  }

  let normalized = text.replace(/\\/g, "/");
  if (!/\.[a-z0-9]+$/i.test(normalized)) {
    normalized = `${normalized}.png`;
  }

  if (normalized.startsWith("clubs/")) {
    return `/static/${normalized}`;
  }
  if (normalized.startsWith("static/")) {
    return `/${normalized}`;
  }

  return `/static/clubs/${normalized}`;
}

function normalizeOfficer(rawOfficer) {
  const officer = rawOfficer && typeof rawOfficer === "object" ? rawOfficer : {};
  return {
    name: String(officer.name || "").trim(),
    entry_number: String(
      officer.entry_number || officer.entry_no || officer.roll_no || officer.id || ""
    ).trim(),
    phone_number: String(officer.phone_number || officer.phone || officer.contact || "").trim(),
  };
}

function normalizeProfile(rawProfile) {
  const profile = rawProfile && typeof rawProfile === "object" ? rawProfile : {};
  const id = String(profile.id || "").trim();
  return {
    id,
    club_name: String(profile.club_name || profile.name || "").trim(),
    club_logo_url: id ? `/static/clubs/${id}.png` : "",
    secretary: normalizeOfficer(profile.secretary || profile.club_secretary),
    representative: normalizeOfficer(profile.representative || profile.club_representative),
  };
}

function profileOptionLabel(profile) {
  return profile.club_name || "Club Profile";
}

function formatOfficer(officer) {
  return [officer.name, officer.entry_number, officer.phone_number]
    .map((value) => String(value || "").trim())
    .filter(Boolean)
    .join("\n") || "-";
}

function renderClubLogo(clubLogoUrl) {
  clubLogos.innerHTML = "";
  const src = String(clubLogoUrl || "").trim();
  if (!src) {
    return;
  }

  const img = document.createElement("img");
  img.src = src;
  img.alt = "Club logo";
  img.loading = "lazy";
  clubLogos.appendChild(img);
}

function renderSelectedProfile(profileId) {
  const selected = profiles.find((item) => item.id === profileId);
  if (!selected) {
    clubPreview.hidden = true;
    return;
  }

  clubTitle.textContent = selected.club_name || "Club";
  clubSecretary.textContent = formatOfficer(selected.secretary);
  clubRepresentative.textContent = formatOfficer(selected.representative);
  renderClubLogo(selected.club_logo_url);

  clubPreview.hidden = false;
}

function setProfileOptions() {
  clubProfileInput.innerHTML = "";

  if (!profiles.length) {
    const option = document.createElement("option");
    option.value = "";
    option.textContent = "No club profile available";
    clubProfileInput.appendChild(option);
    clubProfileInput.disabled = true;
    submitBtn.disabled = false;
    return;
  }

  profiles.forEach((profile) => {
    const option = document.createElement("option");
    option.value = profile.id;
    option.textContent = profileOptionLabel(profile);
    clubProfileInput.appendChild(option);
  });

  clubProfileInput.disabled = false;
  clubProfileInput.value = profiles[0].id;
  renderSelectedProfile(clubProfileInput.value);
  submitBtn.disabled = false;
}

async function loadClubProfiles() {
  submitBtn.disabled = true;
  clubProfileInput.disabled = true;

  try {
    const response = await fetch("/static/clubs.json", { cache: "no-store" });
    if (!response.ok) {
      throw new Error(`Unable to load club profiles (${response.status})`);
    }

    const payload = await response.json();
    const rawProfiles = Array.isArray(payload?.profiles)
      ? payload.profiles
      : (Array.isArray(payload) ? payload : []);

    profiles = rawProfiles
      .map(normalizeProfile)
      .filter((profile) => profile.id && profile.club_name);

    setProfileOptions();
  } catch (_error) {
    profiles = [];
    setProfileOptions();
    setStatus("Could not load clubs.json. Check /static/clubs.json", "error");
  }
}

clubProfileInput.addEventListener("change", () => {
  renderSelectedProfile(clubProfileInput.value);
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const file = fileInput.files?.[0];
  if (!file) {
    setStatus("Please choose a CSV file first.", "error");
    return;
  }

  const projectName = String(projectNameInput.value || "").trim();
  if (!projectName) {
    setStatus("Please enter a project name.", "error");
    return;
  }

  const selectedClubId = clubProfileInput.value;

  const payload = new FormData();
  payload.append("file", file);
  payload.append("club_profile_id", selectedClubId);
  payload.append("project_name", projectName);

  submitBtn.disabled = true;
  setStatus("Scraping pages and generating PDF. This may take a while...", "pending");

  try {
    const response = await fetch("/generate-costing", {
      method: "POST",
      body: payload,
    });

    if (!response.ok) {
      let errorMessage = `Request failed (${response.status})`;
      try {
        const data = await response.json();
        if (data?.detail) {
          errorMessage = data.detail;
        }
      } catch (_unused) {
        // Keep generic fallback text.
      }
      throw new Error(errorMessage);
    }

    const blob = await response.blob();
    const href = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = href;
    link.download = "BOM_Costing_Report.pdf";
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(href);

    setStatus("PDF generated. Download should start automatically.", "success");
  } catch (error) {
    const message = error instanceof Error ? error.message : "Unexpected error while generating report.";
    setStatus(message, "error");
  } finally {
    submitBtn.disabled = false;
  }
});

loadClubProfiles();
