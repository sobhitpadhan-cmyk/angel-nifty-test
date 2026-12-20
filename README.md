# Angel One Nifty Test

Chhota sa test page: Angel One SmartAPI se Nifty 50 ka live price laakar
dikhata hai. Sirf data — koi order nahi lagta.

## Render dashboard me settings dalna (owner ke liye)

1. https://dashboard.render.com kholo aur login karo.
2. **angel-nifty-test** service par click karo.
3. Left side me **Environment** par click karo.
4. **Add Environment Variable** dabakar ye 4 naam ek-ek karke dalo,
   value me apni asli cheez likho:
   - `ANGEL_API_KEY` — SmartAPI app ki API key
   - `ANGEL_CLIENT_CODE` — tumhara Angel One client code
   - `ANGEL_PIN` — 4 digit wala PIN
   - `ANGEL_TOTP_SECRET` — authenticator setup wali base32 secret key
     (6 digit wala code nahi, uske peeche wali lambi key)
5. **Save Changes** dabao. Service khud restart hogi (1-2 minute).
6. Service ka URL kholo — Nifty 50 ka price dikhna chahiye.

Ye values sirf Render dashboard me dalna, chat ya code me kabhi nahi.
