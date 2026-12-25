export const CATEGORIES = [
  {
    id: '',
    label: 'All Products',
    shortLabel: 'All Products',
    sourceLabel: 'All 6 FinBase policy PDFs',
    headline: 'How can we help you today?',
    description:
      'Ask across Fixed Deposits, UPI settlements, Credit Cards, Savings Accounts, Personal Loans, or KYC compliance. Every answer includes verifiable document citations.',
    suggestions: [
      {
        tag: 'Fixed Deposits',
        text: 'What is the minimum fixed deposit amount and senior citizen FD rate?',
      },
      {
        tag: 'Payments & UPI',
        text: 'When will a failed UPI transaction be reversed and what is the limit after a PIN reset?',
      },
      {
        tag: 'Credit Cards',
        text: 'What are the annual fee and cashback benefits of the FinBase Neo Credit Card?',
      },
      {
        tag: 'Personal Loans',
        text: 'What is the foreclosure charge if I close my personal loan within 18 months?',
      },
      {
        tag: 'KYC & Security',
        text: 'What documents are required for Video KYC?',
      },
      {
        tag: 'Abstention Test',
        text: 'Does FinBase provide a home loan with a 30-year tenure?',
        unsupported: true,
      },
    ],
  },
  {
    id: 'fixed_deposits_wealth',
    label: 'Fixed Deposits',
    shortLabel: 'Fixed Deposits & Wealth',
    sourceLabel: 'sample_1.pdf · Fixed Deposits & Wealth Products',
    headline: 'Fixed Deposits & Wealth Support',
    description:
      'Ask about FD interest rates, senior citizen benefits, premature withdrawal penalties, TDS / Form 15G & 15H, Mutual Fund SIPs, or 24K Digital Gold.',
    suggestions: [
      {
        tag: 'Rates',
        text: 'What is the difference between regular and senior citizen FD interest rates for a 1-year deposit?',
      },
      {
        tag: 'Withdrawal',
        text: 'What penalty applies if I break my fixed deposit within 7 days vs after 7 days?',
      },
      {
        tag: 'Tax / TDS',
        text: 'What is the TDS threshold and non-PAN TDS deduction rate on FD interest?',
      },
      {
        tag: 'Wealth',
        text: 'What is the minimum amount to start a Mutual Fund SIP and buy 24K digital gold?',
      },
    ],
  },
  {
    id: 'payments_upi',
    label: 'Payments & UPI',
    shortLabel: 'Payments & UPI',
    sourceLabel: 'sample_2.pdf · Payments, UPI & Refund Settlement',
    headline: 'Payments & UPI Support',
    description:
      'Ask about daily UPI limits, PIN-reset cooling periods, failed transaction auto-reversal timelines, delay compensation, error codes, or merchant disputes.',
    suggestions: [
      {
        tag: 'Limits',
        text: 'What are the UPI transfer limits after resetting my UPI PIN?',
      },
      {
        tag: 'Refund SLA',
        text: 'When will a failed UPI transaction be reversed and what compensation applies if delayed?',
      },
      {
        tag: 'Error Codes',
        text: 'Why did my UPI payment fail with response code U69?',
      },
      {
        tag: 'Disputes',
        text: 'Within how many days must I report an unauthorized merchant debit and when is provisional credit issued?',
      },
    ],
  },
  {
    id: 'credit_cards',
    label: 'Credit Cards',
    shortLabel: 'Credit Cards',
    sourceLabel: 'sample_3.pdf · Credit Cards Handbook',
    headline: 'Credit Cards Support',
    description:
      'Ask about FinBase Neo, Luxe, and Metal card tiers, fees, spend waivers, cashback, lounge visits, forex markup, Minimum Amount Due, or APR.',
    suggestions: [
      {
        tag: 'Neo Card',
        text: 'What are the annual fee and cashback benefits of the FinBase Neo Credit Card?',
      },
      {
        tag: 'Comparison',
        text: 'Compare the annual fee waiver and foreign currency markup of FinBase Luxe and Metal credit cards.',
      },
      {
        tag: 'Billing',
        text: 'How is the Minimum Amount Due calculated and what is the APR on unpaid credit card bills?',
      },
      {
        tag: 'Grace Period',
        text: 'What is the interest-free grace period on FinBase credit cards and when does it apply?',
      },
    ],
  },
  {
    id: 'savings_banking',
    label: 'Savings Accounts',
    shortLabel: 'Savings Accounts',
    sourceLabel: 'sample_4.pdf · Digital Savings Accounts Manual',
    headline: 'Savings Accounts Support',
    description:
      'Ask about zero-balance terms, tiered interest rate slabs, IMPS/NEFT/RTGS limits, debit cards, and free monthly ATM withdrawal allowances.',
    suggestions: [
      {
        tag: 'Balance',
        text: 'Is the FinBase Digital Savings Account a zero-balance account?',
      },
      {
        tag: 'Interest',
        text: 'What interest rate slabs apply to a savings account balance above ₹10,00,000?',
      },
      {
        tag: 'ATM Fees',
        text: 'How many free ATM withdrawals are allowed each month and what is the fee after that?',
      },
      {
        tag: 'Transfers',
        text: 'What are the charges for IMPS, NEFT, and RTGS transfers on a savings account?',
      },
    ],
  },
  {
    id: 'personal_loans',
    label: 'Personal Loans',
    shortLabel: 'Personal Loans',
    sourceLabel: 'sample_5.pdf · Personal Loans Master Policy',
    headline: 'Personal Loans Support',
    description:
      'Ask about eligibility, CIBIL score thresholds, APR tiers, processing fees, EMI bounce penalties, part-prepayment, foreclosure charges, or NOC issuance.',
    suggestions: [
      {
        tag: 'Eligibility',
        text: 'What is the minimum age, monthly salary, and CIBIL score required for a salaried personal loan?',
      },
      {
        tag: 'Fees',
        text: 'What is the personal loan processing fee and its minimum and maximum limits?',
      },
      {
        tag: 'Foreclosure',
        text: 'What is the foreclosure charge if I close my personal loan within 18 months vs after 24 months?',
      },
      {
        tag: 'APR Tiers',
        text: 'What are the personal loan APR tiers based on CIBIL score?',
      },
    ],
  },
  {
    id: 'kyc_security',
    label: 'KYC & Security',
    shortLabel: 'KYC & Security',
    sourceLabel: 'sample_6.pdf · KYC, Compliance & Security',
    headline: 'KYC & Security Support',
    description:
      'Ask about Minimum vs Full KYC limits, accepted OVDs, Video KYC prerequisites and hours, dormant accounts, zero-liability fraud rules, and helplines.',
    suggestions: [
      {
        tag: 'OVD List',
        text: 'What Officially Valid Documents are accepted for KYC?',
      },
      {
        tag: 'Video KYC',
        text: 'What are the requirements and operating hours for Video KYC?',
      },
      {
        tag: 'Fraud Policy',
        text: 'What is the customer fraud liability if reported within 3 days vs 4 to 7 days?',
      },
      {
        tag: 'Helpline',
        text: 'When does a FinBase account become inactive or dormant, and what is the fraud helpline number?',
      },
    ],
  },
]

export const CATEGORY_BY_ID = Object.fromEntries(CATEGORIES.map((c) => [c.id, c]))
