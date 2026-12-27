import type { Page } from "@playwright/test";

import { expect, test, uniqueSuffix } from "../helpers/fixtures";

type Point = [x: number, y: number];

const RED = [255, 0, 0, 255];
const BLUE = [0, 0, 255, 255];
const YELLOW = [255, 255, 0, 255];
const TRANSPARENT = [0, 0, 0, 0];

const canvas = (page: Page) => page.locator(".konvajs-content canvas");
const undoButton = (page: Page) =>
  page.getByRole("button", { name: "元に戻す" });
const redoButton = (page: Page) =>
  page.getByRole("button", { name: "やり直す" });

// カラーピッカーにはラベルが紐付いていないので、並び順で探す
const penColorInput = (page: Page) =>
  page.locator('input[type="color"]').nth(0);
const backgroundColorInput = (page: Page) =>
  page.locator('input[type="color"]').nth(1);

/** マウスで points を順に通る線を描く。座標はキャンバスの左上を原点とする */
async function drawStroke(page: Page, points: Point[]) {
  await canvas(page).scrollIntoViewIfNeeded();
  const box = await canvas(page).boundingBox();
  if (!box) {
    throw new Error("キャンバスが表示されていません");
  }

  const [[startX, startY], ...rest] = points;
  await page.mouse.move(box.x + startX, box.y + startY);
  await page.mouse.down();
  for (const [x, y] of rest) {
    await page.mouse.move(box.x + x, box.y + y, { steps: 10 });
  }
  await page.mouse.up();
}

/** お絵描き画面から投稿し、作品詳細ページに内容が表示されるまで待つ */
async function postDrawing(page: Page, title: string) {
  await page.getByRole("button", { name: "アップロード", exact: true }).click();

  const dialog = page.getByRole("dialog");
  // tegaki_du タグは最初から付いている
  await expect(
    dialog.getByRole("listitem").filter({ hasText: "#tegaki_du" }),
  ).toBeVisible();
  await dialog.getByLabel("タイトル").fill(title);
  await dialog.getByLabel("全年齢", { exact: true }).check();
  await dialog.getByRole("button", { name: "アップロードする" }).click();

  await expect(page).toHaveURL(/\/artwork\/[^/]+$/);
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
}

/** 作品詳細ページに表示されている画像の、指定した座標の色 (RGBA) を返す */
async function postedPixels(page: Page, points: Point[]): Promise<number[][]> {
  const image = page.locator(".carousel-item img");
  await expect(image).toHaveCount(1);

  return image.evaluate(async (element, points) => {
    const resp = await fetch((element as HTMLImageElement).src);
    const bitmap = await createImageBitmap(await resp.blob());
    const context = new OffscreenCanvas(
      bitmap.width,
      bitmap.height,
    ).getContext("2d")!;
    context.drawImage(bitmap, 0, 0);
    return points.map(([x, y]) =>
      Array.from(context.getImageData(x, y, 1, 1).data),
    );
  }, points);
}

test.describe("手書き投稿 (tegaki_du)", () => {
  test("キャンバスに描いた絵を投稿できる", async ({ page, kmcid }) => {
    const title = `手書き投稿 ${uniqueSuffix()}`;

    await page.goto("/");
    await page.getByRole("link", { name: "tegaki_du" }).click();
    await expect(page).toHaveURL("/tegaki");

    await penColorInput(page).fill("#ff0000");
    await page.getByLabel("太さ").fill("20");
    // 右に進んでから下に曲がる線
    await drawStroke(page, [
      [100, 100],
      [300, 100],
      [300, 300],
    ]);
    await expect(undoButton(page)).toBeEnabled();

    await postDrawing(page, title);

    await expect(page.getByRole("link", { name: "#tegaki_du" })).toBeVisible();
    await expect(page.getByRole("link", { name: kmcid }).first()).toBeVisible();
    expect(
      await postedPixels(page, [
        [100, 100],
        [200, 100],
        [300, 200],
        [300, 300],
        // 始点と終点を直線で結んだ中間。軌跡どおりに描かれていれば何も無い
        [200, 200],
      ]),
    ).toEqual([RED, RED, RED, RED, TRANSPARENT]);
  });

  test("塗りつぶし・元に戻す・やり直すの結果が投稿した絵に反映される", async ({
    page,
  }) => {
    const title = `手書き投稿の編集 ${uniqueSuffix()}`;

    await page.goto("/tegaki");
    await page.getByLabel("太さ").fill("20");

    // 「全て消す」で消える線
    await drawStroke(page, [
      [100, 50],
      [300, 50],
    ]);
    await expect(undoButton(page)).toBeEnabled();

    await backgroundColorInput(page).fill("#ffff00");
    page.once("dialog", (dialog) => dialog.accept());
    await page.getByRole("button", { name: "全て消す" }).click();

    // 元に戻してからやり直す線
    await penColorInput(page).fill("#ff0000");
    await drawStroke(page, [
      [100, 150],
      [300, 150],
    ]);
    await undoButton(page).click();
    await redoButton(page).click();
    await expect(redoButton(page)).toBeDisabled();

    // 元に戻したままにする線
    await penColorInput(page).fill("#0000ff");
    await drawStroke(page, [
      [100, 250],
      [300, 250],
    ]);
    await undoButton(page).click();
    await expect(redoButton(page)).toBeEnabled();

    // 元に戻した後に描いた線
    await drawStroke(page, [
      [100, 350],
      [300, 350],
    ]);
    await expect(redoButton(page)).toBeDisabled();

    await postDrawing(page, title);

    expect(
      await postedPixels(page, [
        [200, 50],
        [200, 150],
        [200, 250],
        [200, 350],
      ]),
    ).toEqual([YELLOW, RED, YELLOW, BLUE]);
  });

  test("投稿画面を閉じて描き足すと、描き足した後の絵が投稿される", async ({
    page,
  }) => {
    const title = `手書き投稿の描き足し ${uniqueSuffix()}`;

    await page.goto("/tegaki");
    await penColorInput(page).fill("#ff0000");
    await page.getByLabel("太さ").fill("20");
    await drawStroke(page, [
      [100, 100],
      [300, 100],
    ]);
    await expect(undoButton(page)).toBeEnabled();

    await page
      .getByRole("button", { name: "アップロード", exact: true })
      .click();
    const dialog = page.getByRole("dialog");
    // 先頭がモーダルを閉じるボタンで、残りはタグの削除ボタン
    await dialog.getByRole("button", { name: "Close" }).first().click();
    await expect(dialog).toBeHidden();

    await drawStroke(page, [
      [100, 200],
      [300, 200],
    ]);
    await postDrawing(page, title);

    expect(
      await postedPixels(page, [
        [200, 100],
        [200, 200],
      ]),
    ).toEqual([RED, RED]);
  });
});
