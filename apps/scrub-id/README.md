# scrub-id

Type `=scrub-id`, paste a block of text, and get it back with Indonesian
personal data masked: 16-digit NIK (national ID), NPWP (tax ID), mobile
numbers in `+62` / `08` form, email addresses, and bank or e-wallet account
numbers that follow a common label (rekening, BCA, BRI, BNI, Mandiri, DANA,
OVO, GoPay, ShopeePay). It is a pure transform: no script, no network, the
text never leaves the machine.

## Who it is for

Indonesian freelancers and small-business owners who paste customer chats,
invoices and ID details into AI tools or share them with other people, and
who today delete the sensitive numbers by hand before sending.

## What it saves

One paste instead of hand-redacting every NIK, NPWP, phone number, email and
account number in a block of text before sharing it.

## Permissions

- `copies_to_clipboard`
- `reads_launcher_input`

## Sample

Input:

```text
NIK 3201234567890001 HP 081234567890 email budi@example.com
Transfer ke BCA 1234567890 a.n. Budi
```

Output:

```text
NIK [NIK] HP [phone] email [email]
Transfer ke BCA [account] a.n. Budi
```

All sample data is made up.
