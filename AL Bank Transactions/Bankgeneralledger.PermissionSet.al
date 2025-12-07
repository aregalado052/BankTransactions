permissionset 50437 "Bank - G/L Entries"
{
    Caption = 'Bank - G/L Entries';
    Assignable = true;

    Permissions =
        tabledata "G/L Entry" = RIMD,
        tabledata "Bank Account" = RIMD,
        tabledata "Bank Acc. Reconciliation Line" = RIMD,
        tabledata "Tink Bank Transaction" = RIMD;

}