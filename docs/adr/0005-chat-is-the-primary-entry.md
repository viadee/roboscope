# The chat is the primary entry, the views stay complete

After login the user lands on a prompt, with tiles below it as shortcuts and examples. Every function of the application, from creating a project through checkout, environments, runs and reports to building tests, is reachable by stating a wish there. The assistant proposes a plan and carries it out in agreement with the user. All existing views remain fully usable and reachable from the menu; the chat calls the same functions the buttons call and shows the application's own building blocks (run card, digest, diff, session view), each linking into its view.

We chose this because the users we most want to serve are testers who know their process but not the tool. A prompt lets them start from the wish instead of from the menu structure, and the linked building blocks teach them where things live.

## Considered Options

- **Chat as a side panel** next to the existing views: keeps the menu as the mental model and leaves the newcomer where they are today.
- **Chat as the only way**: loses everyone who is faster by clicking, and makes the product unusable without a model.
- **Chat as primary entry, views complete** (chosen).

## Consequences

Without a configured model provider the product must still be whole: the prompt and its example tiles are hidden and the start page is the dashboard as before. The chat is a deployment feature flag that is off by default, like the other AI functions. Nothing may exist only in the chat.
