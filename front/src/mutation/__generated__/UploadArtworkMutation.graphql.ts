/**
 * @generated SignedSource<<309bddac067a8c2bae6ea0d846a56c77>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type ArtworkRatingEnum = "r_18" | "r_18g" | "safe" | "%future added value";
export type SlackShareOptionEnum = "NONE" | "SHARE_TO_SLACK" | "SHARE_TO_SLACK_WITH_IMAGE" | "%future added value";
export type UploadArtworkInput = {
  caption: string;
  channelIds?: ReadonlyArray<string | null | undefined> | null | undefined;
  clientMutationId?: string | null | undefined;
  files: ReadonlyArray<null>;
  rating: ArtworkRatingEnum;
  shareOption?: SlackShareOptionEnum | null | undefined;
  tags: ReadonlyArray<string>;
  title: string;
  twitterShareOption?: TwitterShareOption | null | undefined;
};
export type TwitterShareOption = {
  share: boolean;
  username?: string | null | undefined;
};
export type UploadArtworkMutation$variables = {
  connections: ReadonlyArray<string>;
  input: UploadArtworkInput;
};
export type UploadArtworkMutation$data = {
  readonly uploadArtwork: {
    readonly artwork: {
      readonly id: string;
    } | null | undefined;
    readonly warnings: ReadonlyArray<string>;
  } | null | undefined;
};
export type UploadArtworkMutation = {
  response: UploadArtworkMutation$data;
  variables: UploadArtworkMutation$variables;
};

const node: ConcreteRequest = (function(){
var v0 = [
  {
    "defaultValue": null,
    "kind": "LocalArgument",
    "name": "connections"
  },
  {
    "defaultValue": null,
    "kind": "LocalArgument",
    "name": "input"
  }
],
v1 = [
  {
    "kind": "Variable",
    "name": "input",
    "variableName": "input"
  }
],
v2 = {
  "alias": null,
  "args": null,
  "concreteType": "Artwork",
  "kind": "LinkedField",
  "name": "artwork",
  "plural": false,
  "selections": [
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "id",
      "storageKey": null
    }
  ],
  "storageKey": null
},
v3 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "warnings",
  "storageKey": null
};
return {
  "fragment": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Fragment",
    "metadata": null,
    "name": "UploadArtworkMutation",
    "selections": [
      {
        "alias": null,
        "args": (v1/*:: as any*/),
        "concreteType": "UploadArtworkPayload",
        "kind": "LinkedField",
        "name": "uploadArtwork",
        "plural": false,
        "selections": [
          (v2/*:: as any*/),
          (v3/*:: as any*/)
        ],
        "storageKey": null
      }
    ],
    "type": "Mutation",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Operation",
    "name": "UploadArtworkMutation",
    "selections": [
      {
        "alias": null,
        "args": (v1/*:: as any*/),
        "concreteType": "UploadArtworkPayload",
        "kind": "LinkedField",
        "name": "uploadArtwork",
        "plural": false,
        "selections": [
          (v2/*:: as any*/),
          {
            "alias": null,
            "args": null,
            "filters": null,
            "handle": "appendNode",
            "key": "",
            "kind": "LinkedHandle",
            "name": "artwork",
            "handleArgs": [
              {
                "kind": "Variable",
                "name": "connections",
                "variableName": "connections"
              },
              {
                "kind": "Literal",
                "name": "edgeTypeName",
                "value": "ArtworkEdge"
              }
            ]
          },
          (v3/*:: as any*/)
        ],
        "storageKey": null
      }
    ]
  },
  "params": {
    "cacheID": "03110383dbccdd990add6ffd9cd783b6",
    "id": null,
    "metadata": {},
    "name": "UploadArtworkMutation",
    "operationKind": "mutation",
    "text": "mutation UploadArtworkMutation(\n  $input: UploadArtworkInput!\n) {\n  uploadArtwork(input: $input) {\n    artwork {\n      id\n    }\n    warnings\n  }\n}\n"
  }
};
})();

(node as any).hash = "732c51960898e263bedf3bda8f876338";

export default node;
