codeunit 50459 "Tink Import Mgt"
{
    procedure ImportTinkTransactions(BcBankAccountNo: Code[20])
    var
        Client: HttpClient;
        Response: HttpResponseMessage;
        Content: HttpContent;
        JsonText: Text;
        RootObj: JsonObject;
        TxArray: JsonArray;
        TxToken: JsonToken;
        TxObj: JsonObject;

        TxRec: Record "Tink Bank Transaction";

        Url: Text;
        BookingDateTxt: Text;
        BookingDate: Date;
        Amount: Decimal;
        Description: Text[100];
        ExternalId: Code[50];
        Currency: Code[10];


        TxArrayToken: JsonToken;
        i: Integer;



        ExtIdVal: JsonValue;
        DateVal: JsonValue;
        AmountVal: JsonValue;
        CurrVal: JsonValue;
        DescVal: JsonValue;


        ExtIdTok: JsonToken;
        DateTok: JsonToken;
        AmountTok: JsonToken;
        CurrTok: JsonToken;
        DescTok: JsonToken;







    begin
        Url :=
           'https:///tink/pending-transactions?iban=ES2321005874356587452473';

        if not Client.Get(Url, Response) then
            Error('No se ha podido llamar al servicio Tink.');

        if not Response.IsSuccessStatusCode() then
            Error('Error %1 al llamar al servicio Tink. Detalle: %2',
                  Response.HttpStatusCode(),
                  GetResponseErrorBody(Response));

        Response.Content.ReadAs(JsonText);
        if not RootObj.ReadFrom(JsonText) then
            Error('No se ha podido leer la respuesta JSON.');

        // Suponiendo que la respuesta es:
        // { "bankAccountNo": "BANCO-SANTANDER", "transactions": [ ... ] }





        if RootObj.Contains('transactions') then begin
            RootObj.Get('transactions', TxArrayToken);
            TxArray := TxArrayToken.AsArray();

            for i := 0 to TxArray.Count() - 1 do begin
                TxArray.Get(i, TxToken);
                TxObj := TxToken.AsObject();

                // externalId
                if TxObj.Get('externalId', ExtIdTok) then
                    ExternalId :=
                    CopyStr(ExtIdTok.AsValue().AsText(), 1, MaxStrLen(ExternalId));

                // bookingDate
                if TxObj.Get('bookingDate', DateTok) then begin
                    BookingDateTxt := DateTok.AsValue().AsText(); // "2025-11-22"
                    BookingDate := CreateDateFromIso(BookingDateTxt);
                end;

                // amount
                if TxObj.Get('amount', AmountTok) then
                    Amount := AmountTok.AsValue().AsDecimal();

                // currency
                if TxObj.Get('currency', CurrTok) then
                    Currency :=
                    CopyStr(CurrTok.AsValue().AsText(), 1, MaxStrLen(Currency));

                // description
                if TxObj.Get('description', DescTok) then
                    Description :=
                    CopyStr(DescTok.AsValue().AsText(), 1, MaxStrLen(Description));

                // Evitar duplicados por External Id
                TxRec.Reset();
                TxRec.SetRange("External Id", ExternalId);
                if TxRec.IsEmpty() then begin


                    TxRec.Reset();
                    if TxRec.FindLast() then
                        TxRec."Entry No." := TxRec."Entry No." + 1
                    else
                        TxRec."Entry No." := 1;
                    TxRec."Bank Account No." := BcBankAccountNo;
                    TxRec."Booking Date" := BookingDate;
                    TxRec."Amount" := Amount;
                    TxRec."Currency Code" := Currency;
                    TxRec.Description := Description;
                    TxRec."External Id" := ExternalId;
                    TxRec."Imported" := false;
                    TxRec.Insert();
                end;
            end;
        end;

    end;

    local procedure GetResponseErrorBody(Response: HttpResponseMessage): Text
    var
        Content: HttpContent;
        BodyText: Text;
    begin
        Response.Content.ReadAs(BodyText);
        exit(BodyText);
    end;

    local procedure CreateDateFromIso(IsoDateTxt: Text): Date
    var
        Year: Integer;
        Month: Integer;
        Day: Integer;
    begin
        // "2025-11-22" -> año, mes, día
        Evaluate(Year, CopyStr(IsoDateTxt, 1, 4));
        Evaluate(Month, CopyStr(IsoDateTxt, 6, 2));
        Evaluate(Day, CopyStr(IsoDateTxt, 9, 2));
        exit(DMY2Date(Day, Month, Year));
    end;

    procedure CreateBankReconciliationFromTink(BcBankAccountNo: Code[20])
    var
        BankRecHdr: Record "Bank Acc. Reconciliation";
        BankRecLine: Record "Bank Acc. Reconciliation Line";
        BankAcc: Record "Bank Account";
        TinkTx: Record "Tink Bank Transaction";
        StatementNo: Code[20];
        LineNo: Integer;
    begin
        // 1. Leer la cuenta bancaria
        if not BankAcc.Get(BcBankAccountNo) then
            Error('No se encuentra la cuenta bancaria %1.', BcBankAccountNo);

        // 2. Calcular el siguiente número de extracto
        if BankAcc."Last Statement No." = '' then
            StatementNo := '1'                    // primer extracto
        else
            StatementNo := IncStr(BankAcc."Last Statement No.");

        // 3. Crear la cabecera de conciliación
        BankRecHdr.Init();
        BankRecHdr."Statement No." := StatementNo;     // mismo contador que todo lo demás
        BankRecHdr."Bank Account No." := BcBankAccountNo;
        BankRecHdr."Statement Date" := Today;
        BankRecHdr.Insert();

        // 4. Actualizar el Last Statement No. en la cuenta bancaria
        BankAcc."Last Statement No." := StatementNo;
        BankAcc.Modify();

        // 5. Crear las líneas desde tus Tink Bank Transaction
        LineNo := 0;
        TinkTx.Reset();
        TinkTx.SetRange("Bank Account No.", BcBankAccountNo);
        TinkTx.SetRange(Imported, false);
        if TinkTx.FindSet() then
            repeat
                LineNo += 10000;

                // Dentro del bucle de TinkTx...
                BankRecLine.Init();
                BankRecLine."Bank Account No." := BcBankAccountNo;
                BankRecLine."Statement No." := StatementNo;
                BankRecLine."Statement Line No." := LineNo;
                BankRecLine."Transaction Date" := TinkTx."Booking Date";
                BankRecLine.Description := TinkTx.Description;
                BankRecLine."Statement Amount" := TinkTx.Amount;

                // NUEVO: enlazar con el movimiento Tink
                BankRecLine."Tink External Id" := TinkTx."External Id";

                BankRecLine.Insert();

                TinkTx.Imported := true;
                TinkTx.Modify();
            until TinkTx.Next() = 0;
    end;
}