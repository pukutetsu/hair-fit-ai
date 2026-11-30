"use strict";

const preview = document.getElementById("preview");
const photo = document.getElementById("photo");
const status = document.getElementById("photo-status");
let photoUrl;
let selection = 0;

function clearPhoto() {
  selection += 1;
  if (photoUrl) URL.revokeObjectURL(photoUrl);
  photoUrl = undefined;
  photo.removeAttribute("src");
  preview.hidden = true;
  status.textContent = "写真は端末内でプレビューします。";
}

async function previewPhoto(input) {
  const file = input.files[0];
  input.value = "";
  if (!file) return;

  const request = ++selection;
  if (file.size > 20 * 1024 * 1024) {
    status.textContent = "20 MB以下の写真を選んでください。";
    return;
  }
  const candidateUrl = URL.createObjectURL(file);
  const candidate = new Image();
  candidate.src = candidateUrl;
  try {
    await candidate.decode();
  } catch {
    URL.revokeObjectURL(candidateUrl);
    if (request === selection) status.textContent = "この写真を表示できません。JPEGやPNGなど別の画像を選んでください。";
    return;
  }
  if (request !== selection) {
    URL.revokeObjectURL(candidateUrl);
    return;
  }
  if (photoUrl) URL.revokeObjectURL(photoUrl);
  photoUrl = candidateUrl;
  photo.src = photoUrl;
  preview.hidden = false;
  status.textContent = "写真を選択しました。写真は端末内にあります。";
}

for (const input of [document.getElementById("camera"), document.getElementById("gallery")]) {
  input.addEventListener("change", () => previewPhoto(input));
}
document.getElementById("remove").addEventListener("click", clearPhoto);
document.getElementById("diagnosis").addEventListener("submit", event => event.preventDefault());
