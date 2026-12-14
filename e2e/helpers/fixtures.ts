import { randomBytes } from "node:crypto";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { test as base, expect, type Page } from "@playwright/test";

import { MockServerClient } from "./mockServer";

const fixturesDir = path.join(
  path.dirname(fileURLToPath(import.meta.url)),
  "../fixtures",
);

export const fixtureImage = (name: string) => path.join(fixturesDir, name);

/** テストデータの衝突を避けるためのランダムな接尾辞 */
export const uniqueSuffix = () => randomBytes(4).toString("hex");

export type UploadArtworkInput = {
  title: string;
  caption?: string;
  tags?: string[];
  rating?: "全年齢" | "R-18" | "R-18G";
  files?: string[];
  slack?: { channels?: string[]; showThumbnail?: boolean };
  twitter?: { username?: string };
};

type Fixtures = {
  /** このテストでログインしているユーザーのKMCID */
  kmcid: string;
  mockServer: MockServerClient;
  /** 作品をアップロード画面から投稿し、作品詳細ページに遷移するまで待つ */
  uploadArtwork: (input: UploadArtworkInput) => Promise<void>;
};

export const test = base.extend<Fixtures>({
  kmcid: async ({}, use) => {
    await use(`e2e-${uniqueSuffix()}`);
  },

  // 本番では nginx が付与するヘッダ。テストごとに別のユーザーとしてアクセスする
  extraHTTPHeaders: async ({ kmcid }, use) => {
    await use({ "X-Forwarded-User": kmcid });
  },

  mockServer: async ({}, use) => {
    const client = new MockServerClient(
      process.env.E2E_MOCK_URL ?? "http://127.0.0.1:18080",
    );
    await use(client);
    await client.clearStubs();
  },

  uploadArtwork: async ({ page }, use) => {
    await use((input) => uploadArtwork(page, input));
  },
});

export { expect };

export async function uploadArtwork(page: Page, input: UploadArtworkInput) {
  await page.goto("/artwork/new");

  await page
    .locator("input#file")
    .setInputFiles(input.files ?? [fixtureImage("me.png")]);
  await page.getByLabel("タイトル").fill(input.title);
  if (input.caption) {
    await page.getByLabel("キャプション").fill(input.caption);
  }
  for (const tag of input.tags ?? []) {
    const tagInput = page.getByLabel("タグ");
    await tagInput.fill(tag);
    await tagInput.press("Enter");
    await expect(
      page.getByRole("listitem").filter({ hasText: `#${tag}` }),
    ).toBeVisible();
  }
  await page.getByLabel(input.rating ?? "全年齢", { exact: true }).check();

  if (input.slack) {
    await page.getByLabel("Slackに通知する").check();
    const showThumbnail = page.getByLabel(/サムネイルを表示する/);
    if (input.slack.showThumbnail === false) {
      await showThumbnail.uncheck();
    } else {
      await showThumbnail.check();
    }
    const channels = input.slack.channels;
    if (channels) {
      for (const [i, channel] of channels.entries()) {
        if (i > 0) {
          await page.getByRole("button", { name: "チャンネルを追加" }).click();
        }
        // タグ入力欄 (datalist付き) も combobox になるので select 要素で探す
        await page.locator("select").nth(i).selectOption({ label: channel });
      }
    }
  }

  if (input.twitter) {
    await page.getByLabel(/Twitterにも投稿する/).check();
    if (input.twitter.username !== undefined) {
      await page.locator("#twitter_name").fill(input.twitter.username);
    }
  }

  await page.getByRole("button", { name: "アップロードする" }).click();

  // 成功すれば作品詳細ページに遷移する。失敗した場合はエラーが表示されるので、タイムアウトを待たずに失敗させる。
  // 競争に負けた側の待機は後でページが閉じられたときに reject されるので、どちらも握りつぶしておく
  const detailURL = /\/artwork\/(?!new)[^/]+$/;
  const uploadError = page.locator("form .alert-danger").first();
  const result = await Promise.race([
    page.waitForURL(detailURL).then(
      () => "navigated" as const,
      () => "unknown" as const,
    ),
    uploadError.waitFor().then(
      () => "failed" as const,
      () => "unknown" as const,
    ),
  ]);
  if (result === "failed") {
    throw new Error(
      `アップロードに失敗しました: ${await uploadError.textContent()}`,
    );
  }
  await expect(page).toHaveURL(detailURL);
}
