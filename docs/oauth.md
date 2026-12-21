# Personal Google Drive authorization

Start with the built-in client in [rclone's Drive setup](https://rclone.org/drive/). If the shared client is rate-limited, you can configure a desktop client that only your own Google account can use.

1. Read [Google's Personal mode guide](https://support.google.com/cloud/answer/15544987?hl=en). Personal mode requires a new application or an existing Personal project. It cannot be selected on an existing External application.
2. Open [Personal mode onboarding](https://console.cloud.google.com/auth/overview/personal) with the account you intend to synchronize. Choose **Desktop app**, name the client and review Google's terms. Save the client ID and secret securely. Keep downloaded credentials outside your checkout and sync folder.
3. Select that project in Google Cloud, check its billing status and enable the Google Drive API. The widget does not require adding a billing account.
4. In `rclone config`, create a Google Drive remote. Enter the client ID and secret at the prompts. Select Drive access for two-way sync. Sign in with the project owner's account and review the permission request.
5. Check `rclone about gdrive:`, substituting your remote's name. Keep the project and OAuth client active while using this connection.

Google exempts Personal mode from the seven-day test-user expiration. You may still need to reconnect if authorization is revoked. Confirm the account and destination before resuming the timer. Never send anyone your rclone configuration or OAuth JSON.
