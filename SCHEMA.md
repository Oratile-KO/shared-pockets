# Database Schema

## Entity Relationship Diagram

Table members {
  id INTEGER [pk, increment]
  member_id TEXT [unique]
  name TEXT [not null]
  date_joined DATE [not null]
}

Table contributions {
  id INTEGER [pk, increment]
  member_id INTEGER
  amount_cents INTEGER [not null]
  date DATE [not null]
}

Table borrowers {
  id INTEGER [pk, increment]
  borrower_id TEXT [unique, not null]
  name TEXT [not null]
}

Table loans {
  id INTEGER [pk, increment]
  loan_id TEXT [unique]
  borrower_type TEXT [not null]
  member_id INTEGER
  borrower_id INTEGER
  amount_cents INTEGER [not null]
  date_issued DATE [not null]
  status TEXT [not null]
}

Table repayments {
  id INTEGER [pk, increment]
  repayment_id TEXT [unique]
  amount_cents INTEGER [not null]
  date DATE [not null]
}

Table repayment_allocations {
  id INTEGER [pk, increment]
  repayment_id INTEGER
  loan_id INTEGER
  amount_cents INTEGER [not null]
}

// Relationships
Ref: members.id < contributions.member_id
Ref: members.id < loans.member_id
Ref: borrowers.id < loans.borrower_id
Ref: repayments.id < repayment_allocations.repayment_id
Ref: loans.id < repayment_allocations.loan_id

## Visual Snapshot

See [erd.png](./erd.png) for a rendered diagram.