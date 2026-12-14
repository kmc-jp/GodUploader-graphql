// e2e/mockserver の管理API (/__admin/...) のクライアント

export type MockService = "slack" | "gyazo" | "twitter";

export type RecordedRequest = {
  service: MockService;
  endpoint: string;
  method: string;
  path: string;
  headers: Record<string, string[]>;
  params: Record<string, unknown>;
  files: { field: string; filename: string; size: number }[];
  receivedAt: string;
};

export type Stub = {
  service: MockService;
  endpoint: string;
  status?: number;
  body?: unknown;
  /** 差し替える回数。省略または0以下なら解除するまで差し替え続ける */
  times?: number;
};

export class MockServerClient {
  constructor(readonly baseURL: string) {}

  async requests(
    filter: { service?: MockService; endpoint?: string } = {},
  ): Promise<RecordedRequest[]> {
    const url = new URL("/__admin/requests", this.baseURL);
    if (filter.service) url.searchParams.set("service", filter.service);
    if (filter.endpoint) url.searchParams.set("endpoint", filter.endpoint);
    const resp = await fetch(url);
    if (!resp.ok) {
      throw new Error(`failed to fetch recorded requests: ${resp.status}`);
    }
    return (await resp.json()) as RecordedRequest[];
  }

  async addStub(stub: Stub): Promise<void> {
    const resp = await fetch(new URL("/__admin/stubs", this.baseURL), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(stub),
    });
    if (!resp.ok) {
      throw new Error(`failed to add stub: ${resp.status}`);
    }
  }

  async clearStubs(): Promise<void> {
    await fetch(new URL("/__admin/stubs", this.baseURL), { method: "DELETE" });
  }
}

/** Slack の chat.postMessage で送られたメッセージ (添付のテキストを含む) を1つの文字列にする */
export const slackMessageText = (req: RecordedRequest): string =>
  JSON.stringify(req.params);
