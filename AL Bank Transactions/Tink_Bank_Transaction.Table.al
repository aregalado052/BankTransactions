table 50472 "Tink Bank Transaction"
{
    DataClassification = ToBeClassified;

    fields
    {
        field(1; "Entry No."; Integer)
        {
            AutoIncrement = true;
        }

        field(2; "Bank Account No."; Code[20])
        {
            TableRelation = "Bank Account";
        }

        field(3; "Booking Date"; Date) { }
        field(4; "Description"; Text[100]) { }
        field(5; "Amount"; Decimal) { }
        field(6; "Currency Code"; Code[10]) { }

        field(7; "External Id"; Code[50]) { } // tink_transaction_id
        field(8; "Imported"; Boolean) { }      // cuando ya lo pases a diario/conciliación
    }

    keys
    {
        key(PK; "Entry No.")
        {
            Clustered = true;
        }

        key(ExtIdx; "External Id") { }
    }
}


tableextension 50494 "Bank Acc. Rec. Line Tink Ext" extends "Bank Acc. Reconciliation Line"
{
    fields
    {
        field(50001; "Tink External Id"; Code[50])
        {
            Caption = 'Tink External Id';
            DataClassification = CustomerContent;
        }
    }
}
