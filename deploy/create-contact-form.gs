/** Run once in the Google account that will manage the responses. */
function createHairFitContactForm() {
  const properties = PropertiesService.getScriptProperties();
  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const id = properties.getProperty("hairFitContactFormId");
    const form = id ? FormApp.openById(id) : FormApp.create(
      "髪型フィット診断｜プライバシーのお問い合わせ", false
    );
    if (!id) properties.setProperty("hairFitContactFormId", form.getId());

    form.setDescription(
      "髪型フィット診断のプライバシーとデータの取り扱いに関する窓口です。入力内容は、ご連絡への対応に使用します。顔写真、パスワード、本人確認書類などは送らないでください。"
    ).setCollectEmail(false)
      .setLimitOneResponsePerUser(false)
      .setAllowResponseEdits(false)
      .setPublishingSummary(false)
      .setConfirmationMessage("お問い合わせを受け付けました。内容を確認し、必要に応じてご記入のメールアドレスに返信します。");

    const existingTitles = new Set(form.getItems().map(item => item.getTitle()));
    if (!existingTitles.has("返信先メールアドレス")) {
      form.addTextItem()
        .setTitle("返信先メールアドレス")
        .setRequired(true)
        .setValidation(FormApp.createTextValidation().requireTextIsEmail().build());
    }
    if (!existingTitles.has("お問い合わせ内容")) {
      form.addParagraphTextItem().setTitle("お問い合わせ内容").setRequired(true);
    }

    console.log("編集画面: " + form.getEditUrl());
  } finally {
    lock.releaseLock();
  }
}
