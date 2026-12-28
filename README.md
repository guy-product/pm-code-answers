# pm-code-answers

Ask "does the product do X?" in plain words and get a plain answer from the code. Built for product managers, sales and support people who don't read code.

- **Shows its source.** Every line links to the file and line it came from
- **Nothing made up.** A script drops any line whose source does not hold up
- **Explains a "no".** You see the rule that blocks it, or the searches that found nothing
- **Read only.** It never changes your code

## See it

```text
"Can the product send SMS text messages to customers?"
no
- The only outgoing messages the product helps with are team-chat posts (Slack, Teams, ...)
  [brain/core/skills/slack-post/SKILL.md:4]
Searched 658 files: 'sms' 0 matches, 'twilio' 0 matches, 'text message' 0 matches ...
```

## Try it

```bash
claude "install pm-code-answers from https://github.com/guy-product/pm-code-answers using its docs/install.md"
```

## Check a list of customer requests

Lines up your customer requests with your code and shows what's missing to build each one, with proof. What to build stays your call. [How to run it, and how well it sorts](docs/request-check.md).

## More

[Install](docs/install.md) · [How it works](docs/how-it-works.md) · [Score it on your own code](docs/how-it-works.md#score-it-on-your-own-code) · [Tests](docs/how-it-works.md#tests)

MIT license, see [LICENSE](LICENSE).
