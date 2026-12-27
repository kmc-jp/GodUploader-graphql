import { readFileSync } from "node:fs";

import {
  expect,
  fixtureImage,
  test,
  uniqueSuffix,
} from "../helpers/fixtures";

test.describe("作品詳細ページ", () => {
  test("コメントを投稿できる", async ({ page, kmcid, uploadArtwork }) => {
    await uploadArtwork({ title: `コメント ${uniqueSuffix()}` });

    const comment = `すてきな絵ですね ${uniqueSuffix()}`;
    await page.locator("input#text").fill(comment);
    await page.getByRole("button", { name: "コメントする" }).click();

    // コメントは ListGroup.Item (div要素) で表示される
    const item = page.locator(".list-group-item").filter({ hasText: comment });
    await expect(item).toBeVisible();
    await expect(item).toContainText(kmcid);

    // リロードしても残っている (DBに保存されている)
    await page.reload();
    await expect(item).toBeVisible();
  });

  test("長すぎるコメントは、エラーが表示されて書き直せる", async ({
    page,
    uploadArtwork,
  }) => {
    await uploadArtwork({ title: `長いコメント ${uniqueSuffix()}` });

    const input = page.locator("input#text");
    const submit = page.getByRole("button", { name: "コメントする" });
    const error = page.getByText("コメントは10000文字以内で入力してください");
    const tooLong = "あ".repeat(10001);
    await input.fill(tooLong);
    await submit.click();
    await expect(error).toBeVisible();
    // 入力した内容は失われない
    await expect(input).toHaveValue(tooLong);

    const comment = `短くしたコメント ${uniqueSuffix()}`;
    await input.fill(comment);
    await submit.click();
    await expect(
      page.locator(".list-group-item").filter({ hasText: comment }),
    ).toBeVisible();
    await expect(error).toBeHidden();
    await expect(input).toHaveValue("");
  });

  test("いいねできる", async ({ page, kmcid, uploadArtwork }) => {
    await uploadArtwork({ title: `いいね ${uniqueSuffix()}` });

    const likeIcon = page.locator(
      `a[href="/users/${kmcid}"]:has(.bi-heart-fill)`,
    );
    await expect(likeIcon).toHaveCount(0);

    await page.locator("button:has(.bi-heart-fill)").click();
    await expect(likeIcon).toHaveCount(1);

    await page.reload();
    await expect(likeIcon).toHaveCount(1);
  });

  test("作品情報を編集できる", async ({ page, uploadArtwork }) => {
    const suffix = uniqueSuffix();
    await uploadArtwork({
      title: `編集前 ${suffix}`,
      tags: [`編集前タグ${suffix}`],
    });

    await page.getByRole("button", { name: "情報の編集" }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog.getByText("神絵の情報編集")).toBeVisible();

    await dialog.getByLabel("タイトル").fill(`編集後 ${suffix}`);
    await dialog.getByLabel("キャプション").fill("編集後のキャプション");
    await dialog
      .getByRole("listitem")
      .filter({ hasText: `#編集前タグ${suffix}` })
      .getByRole("button")
      .click();
    const tagInput = dialog.getByLabel("タグ");
    await tagInput.fill(`編集後タグ${suffix}`);
    await tagInput.press("Enter");
    await dialog.getByRole("button", { name: "保存する" }).click();
    await expect(dialog).toBeHidden();

    await page.reload();
    await expect(
      page.getByRole("heading", { name: `編集後 ${suffix}` }),
    ).toBeVisible();
    await expect(page.getByText("編集後のキャプション")).toBeVisible();
    await expect(
      page.getByRole("link", { name: `#編集後タグ${suffix}` }),
    ).toBeVisible();
    await expect(
      page.getByRole("link", { name: `#編集前タグ${suffix}` }),
    ).toHaveCount(0);
  });

  test("アップロードした画像を差し替えられる", async ({
    page,
    uploadArtwork,
  }) => {
    await uploadArtwork({
      title: `差し替え ${uniqueSuffix()}`,
      files: [fixtureImage("me.png"), fixtureImage("small.png")],
    });

    const images = page.locator(".carousel-item img");
    await expect(images).toHaveCount(2);
    const imageURLs = () =>
      images.evaluateAll((imgs) =>
        imgs.map((img) => (img as HTMLImageElement).src),
      );
    const before = await imageURLs();

    await page.getByRole("button", { name: "情報の編集" }).click();
    const dialog = page.getByRole("dialog");
    await dialog
      .getByLabel("2枚目の画像を差し替える")
      .setInputFiles(fixtureImage("me.jpg"));
    await expect(dialog.locator('img[src^="blob:"]')).toHaveCount(1);
    await dialog.getByRole("button", { name: "保存する" }).click();
    await expect(dialog).toBeHidden();

    // リロードしなくても差し替え後の画像が表示される
    await expect.poll(async () => (await imageURLs())[1]).not.toBe(before[1]);

    await page.reload();
    await expect(images).toHaveCount(2);
    const after = await imageURLs();
    expect(after[0]).toBe(before[0]);
    expect(after[1]).not.toBe(before[1]);
    const resp = await page.request.get(after[1]);
    expect(resp.ok()).toBe(true);
    expect(await resp.body()).toEqual(readFileSync(fixtureImage("me.jpg")));
  });

  test("差し替える画像の形式が不正なときはエラーが表示され、作品は変更されない", async ({
    page,
    uploadArtwork,
  }) => {
    const title = `差し替え失敗 ${uniqueSuffix()}`;
    await uploadArtwork({ title });

    await page.getByRole("button", { name: "情報の編集" }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("タイトル").fill("変更されないタイトル");
    await dialog.getByLabel("1枚目の画像を差し替える").setInputFiles({
      name: "hello.png",
      mimeType: "image/png",
      buffer: Buffer.from("hello"),
    });
    await dialog.getByRole("button", { name: "保存する" }).click();
    await expect(
      dialog.getByText(/アップロードできるのはGIF, PNG, JPEG形式の画像のみです/),
    ).toBeVisible();

    await page.reload();
    await expect(page.getByRole("heading", { name: title })).toBeVisible();
  });

  test("作品を削除できる", async ({ page, uploadArtwork }) => {
    await uploadArtwork({ title: `削除 ${uniqueSuffix()}` });
    const artworkURL = page.url();

    page.once("dialog", (dialog) => dialog.accept());
    await page.getByRole("button", { name: "この神絵を削除する" }).click();
    await page.waitForURL((url) => url.pathname === "/");

    await page.goto(artworkURL);
    await expect(page.getByText("作品が見つかりません")).toBeVisible();
  });

  test("他人の作品は編集・削除できない", async ({
    browser,
    page,
    uploadArtwork,
  }, testInfo) => {
    const title = `他人の作品 ${uniqueSuffix()}`;
    await uploadArtwork({ title });
    const artworkURL = page.url();

    const otherContext = await browser.newContext({
      baseURL: testInfo.project.use.baseURL,
      extraHTTPHeaders: { "X-Forwarded-User": `e2e-other-${uniqueSuffix()}` },
    });
    try {
      const otherPage = await otherContext.newPage();
      await otherPage.goto(artworkURL);
      await expect(
        otherPage.getByRole("heading", { name: title }),
      ).toBeVisible();
      await expect(
        otherPage.getByRole("button", { name: "情報の編集" }),
      ).toHaveCount(0);
      await expect(
        otherPage.getByRole("button", { name: "この神絵を削除する" }),
      ).toHaveCount(0);
    } finally {
      await otherContext.close();
    }
  });
});
