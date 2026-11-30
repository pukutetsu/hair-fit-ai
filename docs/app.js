"use strict";

const preview = document.getElementById("preview");
const photo = document.getElementById("photo");
const status = document.getElementById("photo-status");
let photoUrl;
let selection = 0;
const form = document.getElementById("diagnosis");
const submit = document.getElementById("generate");
const progress = document.getElementById("generation-status");
const cards = document.getElementById("cards");
const results = document.getElementById("results");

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

const connection = document.getElementById("connection");

async function checkConnection() {
  try {
    const reply = await fetch("./api/status", {cache: "no-store"});
    if (!reply.ok || !(await reply.json()).ready) throw Error();
    connection.textContent = "生成すると、写真と悩みをこの画面を配信しているPCに送ります。生成処理で写真を外部サービスに送信したり、履歴に保存したりする機能はありません。";
    submit.disabled = false;
  } catch {
    connection.textContent = "画像生成には、アプリを配信するPCで生成サーバーを起動する必要があります。";
  }
}

function compressedPhoto() {
  const ratio = Math.min(1, 1200 / Math.max(photo.naturalWidth, photo.naturalHeight));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(photo.naturalWidth * ratio));
  canvas.height = Math.max(1, Math.round(photo.naturalHeight * ratio));
  const context = canvas.getContext("2d", {alpha: false});
  context.drawImage(photo, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL("image/jpeg", .9).split(",")[1];
}

function addResult(item) {
  const card = document.createElement("article");
  const image = document.createElement("img");
  image.src = "data:image/png;base64," + item.photo;
  image.alt = item.name + "の試着画像";
  const title = document.createElement("h3");
  title.textContent = item.name;
  const reason = document.createElement("p");
  reason.textContent = item.reason;
  card.append(image, title, reason);
  cards.append(card);
  results.hidden = false;
}

async function streamResults(reply) {
  if (reply.status === 429) throw Error("現在ほかの生成を実行しています。少し待ってからお試しください。");
  if (!reply.ok || !reply.body) throw Error("画像生成サーバーに接続できませんでした。");
  const reader = reply.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let done = false;
  let unmatched = false;
  try {
    while (true) {
      const chunk = await reader.read();
      if (chunk.done) break;
      buffer += decoder.decode(chunk.value, {stream: true});
      let boundary;
      while ((boundary = buffer.indexOf("\n")) !== -1) {
        const event = JSON.parse(buffer.slice(0, boundary));
        buffer = buffer.slice(boundary + 1);
        if (event.type === "error") throw Error(event.message);
        if (event.type === "started") {
          unmatched = !event.matched;
          progress.textContent = "髪型の画像を生成しています。";
        }
        if (event.type === "result") {
          addResult(event);
          progress.textContent = `${cards.childElementCount} / 3 枚を生成しました。`;
        }
        if (event.type === "done") done = true;
      }
    }
    if (!done || cards.childElementCount !== 3) throw Error("画像生成が途中で中断されました。");
    progress.textContent = unmatched
      ? "3枚の画像ができました。入力から対応する悩みを読み取れなかったため、一般的な候補を表示しています。"
      : "3枚の画像ができました。下の結果をご覧ください。";
  } finally {
    await reader.cancel().catch(() => {});
  }
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  if (submit.disabled) return;
  if (!photoUrl || !photo.naturalWidth) {
    progress.textContent = "顔と髪が写った写真を選んでください。";
    return;
  }
  const concern = document.getElementById("concern").value.trim();
  if (!concern) {
    progress.textContent = "髪の悩みや希望を入力してください。";
    return;
  }
  const controls = Array.from(form.elements).filter(element => !element.disabled);
  controls.forEach(element => { element.disabled = true; });
  cards.replaceChildren();
  results.hidden = true;
  progress.textContent = "写真を読み込んでいます。";
  try {
    const reply = await fetch("./api/generate", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({photo: compressedPhoto(), concern}),
    });
    await streamResults(reply);
  } catch (error) {
    progress.textContent = error.message || "画像生成に失敗しました。";
  } finally {
    controls.forEach(element => { element.disabled = false; });
  }
});

checkConnection();
