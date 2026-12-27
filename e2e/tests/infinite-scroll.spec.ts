import type { Page } from "@playwright/test";

import { expect, test, uniqueSuffix } from "../helpers/fixtures";
import { seedArtworks } from "../helpers/seed";

// フロントエンドのページング設定 (front/src/pages/UserDetail.tsx, RecentArtworks.tsx, TaggedArtworks.tsx)
const INITIAL_COUNT = 40;
const PAGE_SIZE = 20;

/** `${prefix} ${from}` から `${prefix} ${to}` まで、新しい順 (番号の降順) のタイトル一覧 */
const titlesDesc = (prefix: string, from: number, to: number) =>
  Array.from({ length: from - to + 1 }, (_, i) => `${prefix} ${from - i}`);

/** 一覧の末尾までスクロールし、追加読み込みのGraphQLリクエストが完了するまで待つ */
async function scrollToLoadMore(page: Page, operationName: string) {
  const loaded = page.waitForResponse((resp) =>
    resp.url().includes(`_trace_opname=${operationName}`),
  );
  await page.getByRole("heading", { level: 3 }).last().scrollIntoViewIfNeeded();
  const resp = await loaded;
  expect(resp.ok()).toBe(true);
}

test.describe("一覧の無限スクロール", () => {
  // 大量の作品を投入するので長めにする
  test.setTimeout(180_000);

  test("ユーザーページで、スクロールするたびに古い作品が追加で読み込まれる", async ({
    page,
    kmcid,
    baseURL,
  }) => {
    const prefix = `ユーザー一覧 ${uniqueSuffix()}`;
    const total = INITIAL_COUNT + PAGE_SIZE + 5; // 40件 → 60件 → 65件 の3段階で読み込まれる
    await seedArtworks(page.request, baseURL!, total, prefix);

    const paginationRequests: string[] = [];
    page.on("request", (req) => {
      if (req.url().includes("_trace_opname=ArtworkListPaginationQuery")) {
        paginationRequests.push(req.url());
      }
    });

    await page.goto(`/users/${kmcid}`);
    const titles = page.getByRole("heading", { level: 3 });
    // 無限スクロールの読み込み中表示 (作品カードごとの画像読み込み中のスピナーとは別物)
    const loader = page.getByTestId("infinite-scroll-loader");

    // 最初は新しい順に40件だけ表示され、スクロールするまで追加の読み込みは行われない
    await expect(titles).toHaveText(titlesDesc(prefix, total, total - 39));
    await expect(loader).toBeVisible();
    expect(paginationRequests).toHaveLength(0);

    // 1回目のスクロールで20件追加される
    await scrollToLoadMore(page, "ArtworkListPaginationQuery");
    await expect(titles).toHaveText(titlesDesc(prefix, total, total - 59));

    // 2回目のスクロールで残りの5件が追加され、これ以上は読み込まない
    await scrollToLoadMore(page, "ArtworkListPaginationQuery");
    await expect(titles).toHaveText(titlesDesc(prefix, total, 1));
    await expect(loader).toBeHidden();
    expect(paginationRequests).toHaveLength(2);

    // 最後まで読み込んだ後は、さらにスクロールしてもリクエストは発生しない
    await page.mouse.wheel(0, 10_000);
    await expect(titles).toHaveCount(total);
    expect(paginationRequests).toHaveLength(2);
  });

  test("最新の絵の一覧で、スクロールすると続きの作品が読み込まれる", async ({
    page,
    baseURL,
  }) => {
    const prefix = `最新一覧 ${uniqueSuffix()}`;
    const total = INITIAL_COUNT + 5;
    await seedArtworks(page.request, baseURL!, total, prefix);

    await page.goto("/artworks");
    const titles = page.getByRole("heading", { level: 3 });

    // 投入した作品が全体で最も新しいので、最初の40件はすべて投入した作品になる
    await expect(titles).toHaveText(titlesDesc(prefix, total, total - 39));

    await scrollToLoadMore(page, "RecentArtworkListPaginationQuery");

    // 続きの読み込みで、残りの5件がその後ろに表示される
    // (他のテストで作られた作品がさらに後ろに続く可能性があるので、件数は下限のみ確認する)
    await expect
      .poll(() => titles.count())
      .toBeGreaterThanOrEqual(INITIAL_COUNT + 5);
    const loadedTitles = await titles.allTextContents();
    expect(loadedTitles.slice(0, INITIAL_COUNT + 5)).toEqual(
      titlesDesc(prefix, total, 1),
    );
  });

  test("タグ別の作品一覧で、スクロールするとそのタグの続きの作品だけが読み込まれる", async ({
    page,
    baseURL,
  }) => {
    const suffix = uniqueSuffix();
    const tag = `無限スクロール${suffix}`;
    const prefix = `タグ一覧 ${suffix}`;
    const total = INITIAL_COUNT + PAGE_SIZE + 5; // 40件 → 60件 → 65件 の3段階で読み込まれる
    await seedArtworks(page.request, baseURL!, total, prefix, { tags: [tag] });
    // 別のタグの作品が最新でも、一覧には出てこない
    const otherPrefix = `別のタグ ${suffix}`;
    await seedArtworks(page.request, baseURL!, 2, otherPrefix, {
      tags: [`別${suffix}`],
    });

    await page.goto(`/tagged_artworks/${encodeURIComponent(tag)}`);
    const titles = page.getByRole("heading", { level: 3 });
    const loader = page.getByTestId("infinite-scroll-loader");
    await expect(titles).toHaveText(titlesDesc(prefix, total, total - 39));
    await expect(loader).toBeVisible();

    await scrollToLoadMore(page, "TaggedArtworkListPaginationQuery");
    await expect(titles).toHaveText(titlesDesc(prefix, total, total - 59));

    await scrollToLoadMore(page, "TaggedArtworkListPaginationQuery");
    await expect(titles).toHaveText(titlesDesc(prefix, total, 1));
    await expect(loader).toBeHidden();
  });

  test("年齢制限で絞り込んだ一覧では、続きの読み込みもその年齢制限の作品だけになる", async ({
    page,
    baseURL,
  }) => {
    const suffix = uniqueSuffix();
    const r18Prefix = `R-18一覧 ${suffix}`;
    const total = INITIAL_COUNT + 5;
    await seedArtworks(page.request, baseURL!, total, r18Prefix, {
      rating: "r_18",
    });
    // 全年齢の作品が最新でも、R-18の一覧には出てこない
    await seedArtworks(page.request, baseURL!, 3, `全年齢 ${suffix}`);

    await page.goto("/artworks?mode=r_18");
    const titles = page.getByRole("heading", { level: 3 });
    await expect(titles).toHaveText(titlesDesc(r18Prefix, total, total - 39));

    await scrollToLoadMore(page, "RecentArtworkListPaginationQuery");
    await expect
      .poll(() => titles.count())
      .toBeGreaterThanOrEqual(INITIAL_COUNT + 5);
    const loadedTitles = await titles.allTextContents();
    expect(loadedTitles.slice(0, INITIAL_COUNT + 5)).toEqual(
      titlesDesc(r18Prefix, total, 1),
    );
    expect(loadedTitles.some((t) => t.startsWith(`全年齢 ${suffix}`))).toBe(
      false,
    );
  });
});
