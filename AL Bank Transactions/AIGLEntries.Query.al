query 50432 "AI G/L Entries"
{
    QueryType = Normal;

    elements
    {
        dataitem(GLEntry; "G/L Entry")
        {
            column(EntryNo; "Entry No.") { }
            column(PostingDate; "Posting Date") { }
            column(DocumentNo; "Document No.") { }
            column(Description; Description) { }
            column(GLAccountNo; "G/L Account No.") { }
            column(Amount; Amount) { }
            column(GlobalDim1; "Global Dimension 1 Code") { }
            column(GlobalDim2; "Global Dimension 2 Code") { }
            column(BalAccountType; "Bal. Account Type") { }
            column(BalAccountNo; "Bal. Account No.") { }
        }
    }
}
