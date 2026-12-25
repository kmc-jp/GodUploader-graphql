/**
 * @generated SignedSource<<9f71b7227cbaf09054006804795c2241>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type DeleteArtworkInput = {
  clientMutationId?: string | null | undefined;
  id: string;
};
export type DeleteArtworkMutation$variables = {
  connections: ReadonlyArray<string>;
  input: DeleteArtworkInput;
};
export type DeleteArtworkMutation$data = {
  readonly deleteArtwork: {
    readonly deletedArtworkId: string | null | undefined;
  } | null | undefined;
};
export type DeleteArtworkMutation = {
  response: DeleteArtworkMutation$data;
  variables: DeleteArtworkMutation$variables;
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
  "kind": "ScalarField",
  "name": "deletedArtworkId",
  "storageKey": null
};
return {
  "fragment": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Fragment",
    "metadata": null,
    "name": "DeleteArtworkMutation",
    "selections": [
      {
        "alias": null,
        "args": (v1/*:: as any*/),
        "concreteType": "DeleteArtworkPayload",
        "kind": "LinkedField",
        "name": "deleteArtwork",
        "plural": false,
        "selections": [
          (v2/*:: as any*/)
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
    "name": "DeleteArtworkMutation",
    "selections": [
      {
        "alias": null,
        "args": (v1/*:: as any*/),
        "concreteType": "DeleteArtworkPayload",
        "kind": "LinkedField",
        "name": "deleteArtwork",
        "plural": false,
        "selections": [
          (v2/*:: as any*/),
          {
            "alias": null,
            "args": null,
            "filters": null,
            "handle": "deleteEdge",
            "key": "",
            "kind": "ScalarHandle",
            "name": "deletedArtworkId",
            "handleArgs": [
              {
                "kind": "Variable",
                "name": "connections",
                "variableName": "connections"
              }
            ]
          }
        ],
        "storageKey": null
      }
    ]
  },
  "params": {
    "cacheID": "5e2f0a6753b37311138f875e0f88cde9",
    "id": null,
    "metadata": {},
    "name": "DeleteArtworkMutation",
    "operationKind": "mutation",
    "text": "mutation DeleteArtworkMutation(\n  $input: DeleteArtworkInput!\n) {\n  deleteArtwork(input: $input) {\n    deletedArtworkId\n  }\n}\n"
  }
};
})();

(node as any).hash = "f58f8842a9eef2551da0b514cb0e9aca";

export default node;
