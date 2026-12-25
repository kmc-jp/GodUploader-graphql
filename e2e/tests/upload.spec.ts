import { readFileSync } from "node:fs";
import type { Locator, Page } from "@playwright/test";

import {
  expect,
  fixtureImage,
  test,
  uniqueSuffix,
} from "../helpers/fixtures";

const IMAGES = ["me.png", "me.jpg", "small.png"];

/** 画像の内容から、どのフィクスチャかを調べてファイル名を返す */
const identifyImage = (content: Buffer) =>
  IMAGES.find((name) => content.equals(readFileSync(fixtureImage(name)))) ??
  "unknown";

/** アップロード画面に並んでいる画像 */
const previews = (page: Page) =>
  page.locator('[aria-roledescription="sortable"]');

/** アップロード画面のプレビューの並び順を、フィクスチャのファイル名で返す */
async function previewOrder(page: Page): Promise<string[]> {
  // プレビューは背景画像 (blob URL) なので、ブラウザ内で中身を取得する
  const contents = await previews(page).evaluateAll((elements) =>
    Promise.all(
      elements.map(async (element) => {
        const url = (element as HTMLElement).style.backgroundImage.replace(
          /^url\("(.*)"\)$/,
          "$1",
        );
        const buffer = await (await fetch(url)).arrayBuffer();
        return Array.from(new Uint8Array(buffer));
      }),
    ),
  );
  return contents.map((content) => identifyImage(Buffer.from(content)));
}

/** 作品詳細ページの画像の並び順を、フィクスチャのファイル名で返す */
async function detailOrder(page: Page): Promise<string[]> {
  const urls = await page
    .locator(".carousel-item img")
    .evaluateAll((images) =>
      images.map((image) => (image as HTMLImageElement).src),
    );
  return Promise.all(
    urls.map(async (url) =>
      identifyImage(await (await page.request.get(url)).body()),
    ),
  );
}

/** マウスで source を target の位置までドラッグ&ドロップする */
async function dragAndDrop(page: Page, source: Locator, target: Locator) {
  await source.scrollIntoViewIfNeeded();
  const from = await source.boundingBox();
  const to = await target.boundingBox();
  if (!from || !to) {
    throw new Error("ドラッグ対象の画像が表示されていません");
  }

  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
  await page.mouse.down();
  // dnd-kit は pointermove を見て移動先を決めるので、少しずつ動かす
  await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, {
    steps: 10,
  });
  await page.mouse.up();
}

/** キーボードで index 番目の画像をつかみ、key を1回押した位置に移動して確定する */
async function moveWithKeyboard(
  page: Page,
  index: number,
  key: "ArrowLeft" | "ArrowRight",
) {
  const announcement = page.locator('[aria-live="assertive"]');
  const source = previews(page).nth(index);
  const target = previews(page).nth(
    key === "ArrowRight" ? index + 1 : index - 1,
  );

  await source.focus();
  await source.press("Space");
  // つかめると、現在の位置が読み上げられる
  await expect(announcement).toContainText("was moved over");
  // つかんだ直後 (数十ミリ秒) の矢印キーは無視されることがあるので、移動先の画像がずれるまで押し直す
  await expect(async () => {
    await page.keyboard.press(key);
    await expect(target).toHaveCSS(
      "transform",
      /^matrix\(1, 0, 0, 1, -?[1-9]/,
      { timeout: 1_000 },
    );
  }).toPass();
  await page.keyboard.press("Space");
  await expect(announcement).toContainText("was dropped");
}

test.describe("作品のアップロード", () => {
  test("アップロードすると作品詳細ページに遷移し、内容が表示される", async ({
    page,
    kmcid,
    uploadArtwork,
  }) => {
    const suffix = uniqueSuffix();
    const title = `E2Eテスト作品 ${suffix}`;
    const tag = `e2eタグ${suffix}`;

    await uploadArtwork({
      title,
      caption: "E2Eテストのキャプションです",
      tags: [tag],
    });

    await expect(page.getByRole("heading", { name: title })).toBeVisible();
    await expect(page.getByText("E2Eテストのキャプションです")).toBeVisible();
    await expect(page.getByRole("link", { name: `#${tag}` })).toBeVisible();
    await expect(page.getByRole("link", { name: kmcid }).first()).toBeVisible();
  });

  test("複数の画像をドラッグ&ドロップで並び替えて、その順番で投稿できる", async ({
    page,
  }) => {
    const title = `画像の並び替え ${uniqueSuffix()}`;

    await page.goto("/artwork/new");
    await page.locator("input#file").setInputFiles(IMAGES.map(fixtureImage));
    await expect
      .poll(() => previewOrder(page))
      .toEqual(["me.png", "me.jpg", "small.png"]);

    // 先頭の画像を末尾へ (間の画像は1つずつ前に詰められる)
    await dragAndDrop(page, previews(page).nth(0), previews(page).nth(2));
    await expect
      .poll(() => previewOrder(page))
      .toEqual(["me.jpg", "small.png", "me.png"]);

    // 真ん中の画像を先頭へ
    await dragAndDrop(page, previews(page).nth(1), previews(page).nth(0));
    await expect
      .poll(() => previewOrder(page))
      .toEqual(["small.png", "me.jpg", "me.png"]);

    await page.getByLabel("タイトル").fill(title);
    await page.getByLabel("全年齢", { exact: true }).check();
    await page.getByRole("button", { name: "アップロードする" }).click();

    // 並び替えた後の順番で保存されている
    await expect(page.getByRole("heading", { name: title })).toBeVisible();
    await expect
      .poll(() => detailOrder(page))
      .toEqual(["small.png", "me.jpg", "me.png"]);
  });

  test("複数の画像をキーボードで並び替えられる", async ({ page }) => {
    await page.goto("/artwork/new");
    await page.locator("input#file").setInputFiles(IMAGES.map(fixtureImage));
    await expect
      .poll(() => previewOrder(page))
      .toEqual(["me.png", "me.jpg", "small.png"]);

    // 先頭の画像を1つ右へ
    await moveWithKeyboard(page, 0, "ArrowRight");
    await expect
      .poll(() => previewOrder(page))
      .toEqual(["me.jpg", "me.png", "small.png"]);

    // 末尾の画像を1つ左へ
    await moveWithKeyboard(page, 2, "ArrowLeft");
    await expect
      .poll(() => previewOrder(page))
      .toEqual(["me.jpg", "small.png", "me.png"]);
  });

  test("追加した画像のうち、選んだ画像だけを削除できる", async ({ page }) => {
    await page.goto("/artwork/new");
    await page.locator("input#file").setInputFiles(IMAGES.map(fixtureImage));
    await expect
      .poll(() => previewOrder(page))
      .toEqual(["me.png", "me.jpg", "small.png"]);

    // 削除ボタンはドラッグできる要素の中にあるが、クリックは削除として扱われる
    await previews(page)
      .nth(1)
      .getByRole("button", { name: "この画像を削除する" })
      .click();
    await expect
      .poll(() => previewOrder(page))
      .toEqual(["me.png", "small.png"]);
  });
});
