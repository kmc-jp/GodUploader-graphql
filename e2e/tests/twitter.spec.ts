import { expect, test, uniqueSuffix } from "../helpers/fixtures";

test.describe("Twitterへの共有", () => {
  test("Twitterにも投稿する設定でアップロードすると、画像付きでツイートする", async ({
    page,
    mockServer,
    uploadArtwork,
  }) => {
    const title = `Twitter共有 ${uniqueSuffix()}`;
    const username = `E2E太郎${uniqueSuffix()}`;
    await uploadArtwork({ title, twitter: { username } });
    await expect(page.getByRole("heading", { name: title })).toBeVisible();

    const tweets = (
      await mockServer.requests({
        service: "twitter",
        endpoint: "statuses/update",
      })
    ).filter((r) => String(r.params.status).includes(username));
    expect(tweets).toHaveLength(1);
    expect(tweets[0].params.status).toBe(
      `${username}さんがイラストをアップロードしました！\nタイトル: ${title}\n#KMC_Graphics`,
    );
    expect(tweets[0].headers.Authorization?.[0]).toMatch(/^OAuth /);

    // ツイートに添付されたメディアは、直前にアップロードされたもの
    const mediaUploads = await mockServer.requests({
      service: "twitter",
      endpoint: "media/upload",
    });
    expect(mediaUploads.length).toBeGreaterThan(0);
    expect(tweets[0].params.media_ids).toBeTruthy();
    expect(mediaUploads.at(-1)?.files[0]?.size).toBeGreaterThan(0);
  });

  test("年齢制限のある作品はTwitterに共有できない", async ({ page }) => {
    await page.goto("/artwork/new");
    await page.getByLabel("R-18", { exact: true }).check();

    await expect(page.getByLabel(/Twitterにも投稿する/)).toBeDisabled();
    await expect(
      page.getByText("年齢制限のある作品をTwitterに共有することはできません"),
    ).toBeVisible();
  });
});
