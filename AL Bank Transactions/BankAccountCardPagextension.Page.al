pageextension 50482 "Bank Acc. Tink Ext" extends "Bank Account Card"
{
    actions
    {
        addlast(Processing)
        {
            action(ImportTinkTransactions)
            {
                ApplicationArea = All;
                Caption = 'Importar movimientos Tink';
                Image = Import;

                trigger OnAction()
                var
                    ImportMgt: Codeunit "Tink Import Mgt";
                begin
                    ImportMgt.ImportTinkTransactions("No.");
                end;
            }
            action(ViewTinkPendingTransactions)
            {
                ApplicationArea = All;
                Caption = 'Ver mov. Tink pendientes';
                Image = List; // pon el icono que prefieras

                RunObject = page "Bank Pending Transactions List";
                RunPageLink = "Bank Account No." = FIELD("No.");
            }
            action(CreateTinkBankReconciliation)
            {
                ApplicationArea = All;
                Caption = 'Crear conciliación Tink';
                Image = Process;

                trigger OnAction()
                var
                    ImportMgt: Codeunit "Tink Import Mgt";
                begin
                    ImportMgt.CreateBankReconciliationFromTink("No.");
                end;
            }

        }
    }
}

page 50456 "Bank Pending Transactions List"
{
    PageType = List;
    SourceTable = "Tink Bank Transaction";
    ApplicationArea = All;
    UsageCategory = Lists;
    Caption = 'Bank Pending Transactions';

    SourceTableView = where(Imported = const(false));


    Editable = true;          // ✅ permitir edición en la lista
    InsertAllowed = false;    // opcional: que no creen movimientos a mano
    ModifyAllowed = true;
    DeleteAllowed = true;     // ✅ permitir borrado (tecla Supr o botón Eliminar)

    layout
    {
        area(content)
        {
            repeater(General)
            {
                field("Entry No."; "Entry No.")
                {
                    ApplicationArea = All;
                    Editable = false; // mejor no tocar el PK
                }
                field("Bank Account No."; "Bank Account No.")
                {
                    ApplicationArea = All;
                }
                field("Booking Date"; "Booking Date")
                {
                    ApplicationArea = All;
                }
                field("Description"; "Description")
                {
                    ApplicationArea = All;
                }
                field("Amount"; "Amount")
                {
                    ApplicationArea = All;
                }
                field("Currency Code"; "Currency Code")
                {
                    ApplicationArea = All;
                }
                field("External Id"; "External Id")
                {
                    ApplicationArea = All;
                    Editable = false; // normalmente viene de Tink, mejor no tocarlo
                }
                field("Imported"; "Imported")
                {
                    ApplicationArea = All;
                    // aquí puedes dejar Editable = true si quieres marcar/desmarcar a mano
                }
            }
        }
    }

    actions
    {
        area(Processing)
        {
            action(DeleteSelectedTransactions)
            {
                ApplicationArea = All;
                Caption = 'Eliminar mov. seleccionados';
                Image = Delete;
                Promoted = true;
                PromotedCategory = Process;

                trigger OnAction()
                var
                    TxSel: Record "Tink Bank Transaction";
                    CountLines: Integer;
                begin
                    // Coger los registros seleccionados en la página
                    CurrPage.SetSelectionFilter(TxSel);

                    if TxSel.IsEmpty then
                        exit;

                    CountLines := TxSel.Count;

                    if not Confirm(
                          StrSubstNo(
                              '¿Desea eliminar %1 movimiento(s) Tink seleccionados?',
                              CountLines),
                          false)
                    then
                        exit;

                    if TxSel.FindSet(true) then
                        repeat
                            TxSel.Delete();
                        until TxSel.Next() = 0;
                end;
            }
        }
    }
}


pageextension 50484 "Bank Acc. Rec. Lines Ext" extends "Bank Acc. Reconciliation Lines"
{
    actions
    {
        addlast(Processing)
        {
            action(DeleteSelectedLines)
            {
                ApplicationArea = All;
                Caption = 'Eliminar líneas seleccionadas';
                Image = Delete;
                Promoted = true;
                PromotedCategory = Process;

                trigger OnAction()
                var
                    LinesToDelete: Record "Bank Acc. Reconciliation Line";
                    TinkTx: Record "Tink Bank Transaction";
                    CountLines: Integer;
                begin
                    CurrPage.SetSelectionFilter(LinesToDelete);

                    if LinesToDelete.IsEmpty then
                        exit;

                    CountLines := LinesToDelete.Count;

                    if not Confirm(
                          StrSubstNo(
                              '¿Desea eliminar %1 línea(s) de extracto seleccionadas y marcar sus movimientos Tink como pendientes?',
                              CountLines),
                          false)
                    then
                        exit;

                    if LinesToDelete.FindSet(true) then
                        repeat
                            // Si la línea viene de Tink, desmarcamos Imported
                            if LinesToDelete."Tink External Id" <> '' then begin
                                TinkTx.Reset();
                                TinkTx.SetRange("External Id", LinesToDelete."Tink External Id");
                                TinkTx.SetRange("Bank Account No.", LinesToDelete."Bank Account No.");
                                if TinkTx.FindFirst() then begin
                                    TinkTx.Imported := false;
                                    TinkTx.Modify();
                                end;
                            end;

                            // Borrar la línea de conciliación
                            LinesToDelete.Delete();
                        until LinesToDelete.Next() = 0;
                end;
            }
        }
    }
}


page 50469 "AI G_L Entry API"
{
    PageType = API;
    Caption = 'AI G_L Entry API';
    APIVersion = 'v1.0';
    APIGroup = 'ai';
    APIPublisher = 'AREGALADO';
    EntityName = 'glEntry';
    EntitySetName = 'glEntries';
    SourceTable = "G/L Entry";

    DelayedInsert = true;

    layout
    {
        area(content)
        {
            field(entryNo; "Entry No.") { }
            field(postingDate; "Posting Date") { }
            field(documentNo; "Document No.") { }
            field(description; Description) { }
            field(glAccountNo; "G/L Account No.") { }
            field(amount; Amount) { }
            field(globalDim1; "Global Dimension 1 Code") { }
            field(globalDim2; "Global Dimension 2 Code") { }
        }
    }
}

pageextension 50461 "GenJnl AI Import Ext" extends "General Journal"
{
    actions
    {
        addlast(Processing)
        {

            action(ImportToAuroraIA)
            {
                ApplicationArea = All;
                Caption = 'Enviar a Aurora (IA)';
                Image = Refresh;
                Promoted = true;
                PromotedCategory = Process;

                trigger OnAction()
                var
                    Client: HttpClient;
                    RequestContent: HttpContent;
                    Response: HttpResponseMessage;
                    JsonReq: JsonObject;
                    Body: Text;
                    Headers: HttpHeaders;
                    Choice: Integer;
                    YearChoice: Integer;
                    MonthChoice: Integer;
                    ImportYear: Integer;
                    ImportMonth: Integer;
                    Endpoint: Text;
                    TodayYear: Integer;
                    TodayMonth: Integer;
                    YearMenuTxt: Text;
                begin
                    // 0. Preguntar qué quiere hacer el usuario
                    // 1 = Últimos 18 meses
                    // 2 = Mes actual
                    // 3 = Seleccionar mes (año + mes)
                    Choice := StrMenu('Últimos 18 meses,Mes actual,Seleccionar mes...', 2);
                    if Choice = 0 then
                        exit; // Canceló

                    Clear(JsonReq);
                    // ✅ Aquí calculamos la RUTA BASE según UseLambda
                    RutaIA := GetRutaIA();


                    case Choice of
                        1:
                            begin
                                // 🔵 Opción: últimos 18 meses
                                JsonReq.Add('mode', 'last18months');
                                //Endpoint := 'https://c065622a2617.ngrok-free.app/import/historical';
                                Endpoint := RutaIA + '/import/historical';
                            end;

                        2:
                            begin
                                // 🟢 Opción: mes actual
                                ImportYear := Date2DMY(Today(), 3);
                                ImportMonth := Date2DMY(Today(), 2);

                                JsonReq.Add('mode', 'singleMonth');
                                JsonReq.Add('year', ImportYear);
                                JsonReq.Add('month', ImportMonth);

                                //Endpoint := 'https://c065622a2617.ngrok-free.app/import/monthly';
                                Endpoint := RutaIA + '/import/monthly';
                            end;

                        3:
                            begin
                                // 🟠 Opción: seleccionar año y mes
                                TodayYear := Date2DMY(Today(), 3);
                                TodayMonth := Date2DMY(Today(), 2);

                                // Menú de año: Año actual / Año anterior
                                YearMenuTxt := StrSubstNo('%1,%2', Format(TodayYear), Format(TodayYear - 1));
                                YearChoice := StrMenu(YearMenuTxt, 1);
                                if YearChoice = 0 then
                                    exit;

                                if YearChoice = 1 then
                                    ImportYear := TodayYear
                                else
                                    ImportYear := TodayYear - 1;

                                // Menú de mes: Enero..Diciembre
                                MonthChoice :=
                                StrMenu(
                                    'Enero,Febrero,Marzo,Abril,Mayo,Junio,Julio,Agosto,Septiembre,Octubre,Noviembre,Diciembre',
                                    TodayMonth);

                                if MonthChoice = 0 then
                                    exit;

                                ImportMonth := MonthChoice; // 1..12

                                JsonReq.Add('mode', 'singleMonth');
                                JsonReq.Add('year', ImportYear);
                                JsonReq.Add('month', ImportMonth);

                                Endpoint := 'https://c065622a2617.ngrok-free.app/import/monthly';
                                //Endpoint := RutaIA + '/import/monthly';
                            end;
                    end;

                    // Serializar JSON
                    JsonReq.WriteTo(Body);

                    // Preparar contenido HTTP
                    RequestContent.Clear();
                    RequestContent.WriteFrom(Body);

                    RequestContent.GetHeaders(Headers);
                    Headers.Clear();
                    Headers.Add('Content-Type', 'application/json');

                    // Llamada HTTP
                    if not Client.Post(Endpoint, RequestContent, Response) then
                        Error('No se ha podido llamar a la API de importación.');

                    Response.Content.ReadAs(Body);

                    if not Response.IsSuccessStatusCode() then
                        Error(
                            'Error HTTP %1 al llamar a la API.%2Respuesta: %3',
                            Response.HttpStatusCode(),
                            '\',
                            Body);

                    Message('Respuesta de la API:%1%2', '\', Body);
                end;
            }

            action(RebuildAIEmbeddings)
            {
                ApplicationArea = All;
                Caption = 'Reconstruir embeddings IA';
                Image = Recalculate; // o Process, Refresh...
                Promoted = true;
                PromotedCategory = Process;

                trigger OnAction()
                var
                    Client: HttpClient;
                    RequestContent: HttpContent;
                    Response: HttpResponseMessage;
                    Headers: HttpHeaders;
                    Body: Text;
                begin
                    if not Confirm(
                         'Esto recalculará los embeddings IA para todas las entradas sin embedding en Aurora.%1' +
                         'Puede tardar unos minutos si hay muchos registros.%1%2¿Desea continuar?',
                         false,
                         '\',
                         '\')
                    then
                        exit;

                    // Cuerpo vacío (no necesitamos parámetros)
                    Body := '';

                    RequestContent.Clear();
                    RequestContent.WriteFrom(Body);

                    RequestContent.GetHeaders(Headers);
                    Headers.Clear();
                    Headers.Add('Content-Type', 'application/json');

                    // ✅ Usamos RutaIA
                    RutaIA := GetRutaIA();


                    // ⚠️ Pon aquí tu URL real del endpoint /build_embeddings
                    if not Client.Post(RutaIA + '/build_embeddings', RequestContent, Response) then
                        Error('No se ha podido llamar a la API de reconstrucción de embeddings.');

                    Response.Content.ReadAs(Body);

                    if not Response.IsSuccessStatusCode() then
                        Error(
                          'Error HTTP %1 al llamar a la API de reconstrucción de embeddings.%2Respuesta: %3',
                          Response.HttpStatusCode(),
                          '\',
                          Body);

                    Message('Reconstrucción de embeddings IA completada.%1Respuesta de la API:%1%2', '\', Body);
                end;
            }







            action(AISuggestPosting)
            {
                ApplicationArea = All;
                Caption = 'Sugerencia IA';
                Image = SuggestLines;
                Promoted = true;
                PromotedCategory = Process;

                trigger OnAction()
                var
                    Client: HttpClient;
                    RequestContent: HttpContent;
                    Response: HttpResponseMessage;
                    Headers: HttpHeaders;
                    JsonReq: JsonObject;
                    JsonResp: JsonObject;
                    LinesArray: JsonArray;
                    LineToken: JsonToken;
                    FieldToken: JsonToken;
                    LineObj: JsonObject;

                    GLAcc: Record "G/L Account";
                    BalGLAcc: Record "G/L Account";
                    Vend: Record Vendor;
                    Cust: Record Customer;
                    BankAcc: Record "Bank Account";

                    VendName: Text[100];
                    VendNoFromDesc: Code[20];






                    MainAccType: Enum "Gen. Journal Account Type";
                    BalAccType: Enum "Gen. Journal Account Type";
                    TempAccType: Enum "Gen. Journal Account Type";
                    TempText: Code[20];


                    Body: Text;

                    // Para crear nuevas líneas
                    GenJnlLine: Record "Gen. Journal Line";


                    // Datos comunes de la línea actual
                    JTemplateName: Code[10];
                    JBatchName: Code[10];
                    PostingDate: Date;
                    DocumentNo: Code[20];

                    // Datos por línea sugerida
                    HeaderDesc: Text[100];
                    LineDesc: Text[100];
                    AccountNoTxt: Code[20];
                    BalAccountNoTxt: Code[20];
                    DcTxt: Text[1];
                    AmountDec: Decimal;
                    BalAccountType: Enum "Gen. Journal Account Type";
                    BalAccountNo: Code[20];

                    SalesInvHeader: Record "Sales Invoice Header";
                    CustNoFromDesc: Code[20];






                    i: Integer;
                    NextLineNo: Integer;
                begin
                    // 1. Validaciones básicas sobre la línea actual
                    if Rec.Description = '' then
                        if not Confirm('La descripción está vacía. ¿Quieres pedir igualmente la sugerencia IA?', false) then
                            exit;

                    if Rec.Amount = 0 then
                        if not Confirm('El importe de la línea es 0. ¿Quieres pedir igualmente la sugerencia IA?', false) then
                            exit;

                    // Guardamos datos comunes de la línea actual
                    JTemplateName := Rec."Journal Template Name";
                    JBatchName := Rec."Journal Batch Name";
                    PostingDate := Rec."Posting Date";
                    DocumentNo := Rec."Document No.";
                    BalAccountType := Rec."Bal. Account Type";
                    BalAccountNo := Rec."Bal. Account No.";

                    if not Confirm(
                        'Se generarán nuevas líneas de diario según la propuesta de la IA.%1' +
                        'La línea actual no se utilizará tal cual.%1%2¿Deseas continuar?',
                        false,
                        '\',
                        '\')
                    then
                        exit;

                    // 2. Construir JSON de petición
                    Clear(JsonReq);
                    JsonReq.Add('description', Rec.Description);
                    JsonReq.Add('amount', Rec.Amount);

                    JsonReq.WriteTo(Body);

                    RequestContent.Clear();
                    RequestContent.WriteFrom(Body);

                    RequestContent.GetHeaders(Headers);
                    Headers.Clear();
                    Headers.Add('Content-Type', 'application/json');

                    // 3. Llamar a la API /suggest

                    // ✅ Usamos RutaIA
                    RutaIA := GetRutaIA();

                    if not Client.Post(RutaIA + '/suggest', RequestContent, Response) then
                        Error('No se ha podido llamar a la API de sugerencia IA.');

                    Response.Content.ReadAs(Body);

                    if not Response.IsSuccessStatusCode() then
                        Error(
                        'Error HTTP %1 al llamar a la API de sugerencia IA.%2Respuesta: %3',
                        Response.HttpStatusCode(),
                        '\',
                        Body);

                    // 4. Parsear JSON devuelto
                    Clear(JsonResp);
                    if not JsonResp.ReadFrom(Body) then
                        Error('La respuesta de la IA no es un JSON de objeto válido. Respuesta: %1', Body);

                    // Descripción cabecera (opcional)
                    HeaderDesc := '';
                    if JsonResp.Get('description', FieldToken) then
                        if FieldToken.IsValue() then
                            HeaderDesc :=
                            CopyStr(FieldToken.AsValue().AsText(), 1, MaxStrLen(HeaderDesc));

                    // Array lines
                    if not JsonResp.Get('lines', FieldToken) then
                        Error('La respuesta de la IA no contiene el campo "lines". Respuesta: %1', Body);

                    if not FieldToken.IsArray() then
                        Error('El campo "lines" de la respuesta de la IA no es un array. Respuesta: %1', Body);

                    LinesArray := FieldToken.AsArray();

                    if LinesArray.Count() = 0 then
                        Error('La respuesta de la IA no contiene líneas de asiento. Respuesta: %1', Body);

                    // 5. Opcional: eliminar la línea actual (o poner Amount = 0, según prefieras)
                    Rec.Delete(true);

                    // 6. Calcular siguiente Line No. en este diario
                    GenJnlLine.Reset();
                    GenJnlLine.SetRange("Journal Template Name", JTemplateName);
                    GenJnlLine.SetRange("Journal Batch Name", JBatchName);
                    if GenJnlLine.FindLast() then
                        NextLineNo := GenJnlLine."Line No." + 10000
                    else
                        NextLineNo := 10000;

                    // 7. Crear una línea de diario por cada línea sugerida
                    for i := 0 to LinesArray.Count() - 1 do begin
                        LinesArray.Get(i, LineToken);

                        if not LineToken.IsObject() then
                            Error('Elemento %1 de "lines" no es un objeto JSON. Respuesta: %2', i + 1, Body);


                        LineObj := LineToken.AsObject();

                        // Inicializar campos de la línea sugerida
                        Clear(AccountNoTxt);
                        Clear(BalAccountNoTxt);
                        Clear(LineDesc);
                        AmountDec := 0;
                        DcTxt := '';

                        // accountNo
                        if LineObj.Get('accountNo', FieldToken) and FieldToken.IsValue() then
                            AccountNoTxt := CopyStr(FieldToken.AsValue().AsText(), 1, MaxStrLen(AccountNoTxt));

                        // balAccountNo
                        if LineObj.Get('balAccountNo', FieldToken) and FieldToken.IsValue() then
                            BalAccountNoTxt := CopyStr(FieldToken.AsValue().AsText(), 1, MaxStrLen(BalAccountNoTxt));

                        // amount


                        if LineObj.Get('amount', FieldToken) and FieldToken.IsValue() then
                            AmountDec := FieldToken.AsValue().AsDecimal();


                        // dc (D/H)
                        if LineObj.Get('dc', FieldToken) and FieldToken.IsValue() then
                            DcTxt := CopyStr(FieldToken.AsValue().AsText(), 1, 1);

                        // description
                        if LineObj.Get('description', FieldToken) and FieldToken.IsValue() then
                            LineDesc := CopyStr(FieldToken.AsValue().AsText(), 1, MaxStrLen(LineDesc))
                        else
                            LineDesc := HeaderDesc;

                        // Validaciones básicas
                        if AccountNoTxt = '' then
                            Error('La línea %1 sugerida por la IA no tiene "accountNo". Respuesta: %2', i + 1, Body);

                        if AmountDec = 0 then
                            Error('La línea %1 sugerida por la IA tiene importe 0. Respuesta: %2', i + 1, Body);

                        // Ajustar signo según D/H
                        if UpperCase(DcTxt) = 'H' then
                            AmountDec := -AmountDec;

                        // 🔹 CREAR LA LÍNEA
                        GenJnlLine.Init();
                        GenJnlLine."Journal Template Name" := JTemplateName;
                        GenJnlLine."Journal Batch Name" := JBatchName;
                        GenJnlLine."Line No." := NextLineNo;
                        GenJnlLine."Posting Date" := PostingDate;
                        GenJnlLine."Document No." := DocumentNo;

                        // 1) Detectar TIPO de la cuenta principal (PRIORIDAD: Proveedor, Cliente, Banco, luego G/L)
                        if Vend.Get(AccountNoTxt) or (BalAccountNoTxt = '40000001') then
                            MainAccType := MainAccType::Vendor

                        else
                            if Cust.Get(AccountNoTxt) or (BalAccountNoTxt = '43000001') then
                                MainAccType := MainAccType::Customer
                            else
                                if BankAcc.Get(AccountNoTxt) then
                                    MainAccType := MainAccType::"Bank Account"
                                else
                                    if GLAcc.Get(AccountNoTxt) then
                                        MainAccType := MainAccType::"G/L Account"
                                    else
                                        Error(
                                        'La cuenta principal sugerida por la IA (%1) en la línea %2 no existe como proveedor, cliente, banco ni cuenta contable.',
                                        AccountNoTxt,
                                        i + 1);

                        // 2) Detectar TIPO de la cuenta de contrapartida (si viene), misma prioridad
                        if BalAccountNoTxt <> '' then begin
                            if Vend.Get(BalAccountNoTxt) then
                                BalAccType := BalAccType::Vendor
                            else
                                if Cust.Get(BalAccountNoTxt) then
                                    BalAccType := BalAccType::Customer
                                else
                                    if BankAcc.Get(BalAccountNoTxt) then
                                        BalAccType := BalAccType::"Bank Account"
                                    else
                                        if GLAcc.Get(BalAccountNoTxt) then
                                            BalAccType := BalAccType::"G/L Account"
                                        else
                                            Error(
                                            'La cuenta de contrapartida sugerida por la IA (%1) en la línea %2 no existe como proveedor, cliente, banco ni cuenta contable.',
                                            BalAccountNoTxt,
                                            i + 1);
                        end;

                        // 3) Regla: SOLO intercambiar si la cuenta principal es una 572*** (banco)
                        // y la contrapartida es Proveedor/Cliente/Banco
                        if (MainAccType = MainAccType::"G/L Account") and
                        ((CopyStr(AccountNoTxt, 1, 3) = '572') OR (CopyStr(AccountNoTxt, 1, 3) = '520')) and
                        ((BalAccType = BalAccType::Vendor) or
                            (BalAccType = BalAccType::Customer)
                        or (BalAccType = BalAccType::"Bank Account") or ((BalAccType = BalAccType::"G/L Account") and ((MainAccType <> MainAccType::"Vendor") or (MainAccType <> MainAccType::"Customer"))))



                        then begin


                            // Intercambiamos tipos
                            TempAccType := MainAccType;
                            MainAccType := BalAccType;
                            BalAccType := TempAccType;

                            // Intercambiamos nº de cuenta
                            TempText := AccountNoTxt;
                            AccountNoTxt := BalAccountNoTxt;
                            BalAccountNoTxt := TempText;
                        end;








                        GenJnlLine.Init();
                        GenJnlLine."Journal Template Name" := JTemplateName;
                        GenJnlLine."Journal Batch Name" := JBatchName;
                        GenJnlLine."Line No." := NextLineNo;
                        GenJnlLine."Posting Date" := PostingDate;
                        GenJnlLine."Document No." := DocumentNo;
                        GenJnlLine."Bal. Account No." := BalAccountNo;
                        GenJnlLine."Bal. Account Type" := BalAccountType;




                        // Tipo documento según signo (ejemplo: negativos = pago, positivos = abono/“refund”)

                        // Si la contrapartida es la 43000001 (cuenta genérica de clientes)
                        if BalAccountNoTxt = '43000001' then begin

                            CustNoFromDesc := GetCustomerFromDescription(LineDesc);

                            if CustNoFromDesc <> '' then begin
                                MainAccType := MainAccType::Customer;
                                AccountNoTxt := CustNoFromDesc;
                            end;
                        end;

                        if BalAccountNoTxt = '40000001' then begin

                            VendNoFromDesc := GetVendorFromDescription(LineDesc);




                            if VendNoFromDesc <> '' then begin
                                MainAccType := MainAccType::Vendor;
                                AccountNoTxt := VendNoFromDesc;
                            end;
                        end;









                        // Tipo + cuenta principal
                        GenJnlLine.Validate("Account Type", MainAccType);
                        GenJnlLine.Validate("Account No.", AccountNoTxt);


                        case GenJnlLine."Account Type" of
                            GenJnlLine."Account Type"::Customer:
                                // Cliente:
                                //  - Amount < 0  → el cliente nos paga  -> Payment
                                //  - Amount > 0  → nosotros pagamos al cliente -> Refund
                                if GenJnlLine.Amount > 0 then
                                    GenJnlLine.Validate("Document Type", GenJnlLine."Document Type"::Refund)
                                else
                                    GenJnlLine.Validate("Document Type", GenJnlLine."Document Type"::Payment);

                            GenJnlLine."Account Type"::Vendor:
                                // Proveedor:
                                //  - Amount > 0  → pagamos al proveedor -> Payment
                                //  - Amount < 0  → el proveedor nos paga -> Refund
                                if GenJnlLine.Amount < 0 then
                                    GenJnlLine.Validate("Document Type", GenJnlLine."Document Type"::Refund)
                                else
                                    GenJnlLine.Validate("Document Type", GenJnlLine."Document Type"::Payment);

                            GenJnlLine."Account Type"::"Bank Account":
                                // El banco normalmente sin tipo de documento
                                GenJnlLine.Validate("Document Type", GenJnlLine."Document Type"::" ");

                            else
                                // Resto de casos (G/L, etc.) los dejas como Payment por defecto
                                GenJnlLine.Validate("Document Type", GenJnlLine."Document Type"::Payment);
                        end;




                        GenJnlLine."Bal. Account No." := BalAccountNo;
                        GenJnlLine."Bal. Account Type" := BalAccountType;

                        // Importe y descripción
                        GenJnlLine.Validate(Amount, AmountDec);

                        if LineDesc <> '' then
                            GenJnlLine.Validate(Description, LineDesc);

                        GenJnlLine.Insert(true);
                        NextLineNo += 10000;

                    end;

                    Message(
                    'Sugerencia IA aplicada. Se han creado %1 líneas en el diario %2 / %3.',
                    LinesArray.Count(),
                    JTemplateName,
                    JBatchName);
                end;
            }




        }
    }


    trigger OnOpenPage()
    begin
        // true = API Gateway (Lambda)
        // false = ngrok
        UseLambda := true; // o false según quieras
    end;



    local procedure GetCustomerFromDescription(Description: Text): Code[20]
    var
        Cust: Record Customer;
        SalesInvHeader: Record "Sales Invoice Header";
        InvoiceNo: Code[20];
        CustName: Text[100];
        CustNoFromDesc: Code[20];
    begin


        // 1) Intentar sacar el Nº de factura (F253358) y buscar por factura
        InvoiceNo := ExtractInvoiceNoFromDescription(Description);



        if InvoiceNo <> '' then begin
            // Ajusta si lo guardáis en otro campo, por ejemplo "External Document No."
            SalesInvHeader.Reset();
            SalesInvHeader.SetRange("No.", InvoiceNo);

            if SalesInvHeader.FindFirst() then
                exit(SalesInvHeader."Bill-to Customer No."); // o "Sell-to Customer No."
        end;

        // 2) Si no encuentra por factura, probar por nombre de cliente
        CustName := ExtractCustomerNameFromDescription(Description);
        //TestBuscarPadel();

        if CustName <> '' then
            Cust.Reset();
        Cust.SetRange(Name, CustName);
        if Cust.FindFirst() then
            exit(Cust."No.");



        CustNoFromDesc := FindCustomerBySimilarName(CustName);



        if CustNoFromDesc <> '' then begin

            exit(CustNoFromDesc);
        end;




        exit('');
    end;



    local procedure GetVendorFromDescription(Description: Text): Code[20]
    var
        Vend: Record Vendor;
        PurchaseInvHeader: Record "Purch. Inv. Header";
        InvoiceNo: Code[20];
        VendName: Text[100];
        VendNoFromDesc: Code[20];
    begin



        // Probar por nombre de cliente
        VendName := ExtractVendorNameFromDescription(Description);
        //TestBuscarPadel();

        if VendName <> '' then
            Vend.Reset();
        Vend.SetRange(Name, VendName);
        if Vend.FindFirst() then
            exit(Vend."No.");



        VendNoFromDesc := FindVendorBySimilarName(VendName);



        if VendNoFromDesc <> '' then begin

            exit(VendNoFromDesc);
        end;





        exit('');
    end;


    local procedure ExtractInvoiceNoFromDescription(Description: Text): Code[20]
    var
        Pos: Integer;
        SpacePos: Integer;
        Word: Text[50];
        NumPart: Text[40];
        i: Integer;
        IntValue: Integer;
        Remaining: Text;
    begin
        Pos := 1;

        while Pos <= StrLen(Description) do begin
            Remaining := CopyStr(Description, Pos);
            SpacePos := StrPos(Remaining, ' ');

            if SpacePos = 0 then
                Word := Remaining
            else
                Word := CopyStr(Remaining, 1, SpacePos - 1);

            // Quitar puntuación final tipo "F253358." -> "F253358"
            while (StrLen(Word) > 0) and
                ((Word[StrLen(Word)] = '.') or (Word[StrLen(Word)] = ',') or (Word[StrLen(Word)] = ';')) do
                Word := CopyStr(Word, 1, StrLen(Word) - 1);

            // Buscar palabra que empiece por F y el resto sea numérico
            if StrLen(Word) > 1 then
                if Word[1] = 'F' then begin
                    NumPart := CopyStr(Word, 2);
                    // Comprobar que el resto es numérico
                    if Evaluate(IntValue, NumPart) then
                        exit(CopyStr(Word, 1, 20));
                end;

            if SpacePos = 0 then
                exit('');

            Pos := Pos + SpacePos;
            // Saltar espacios consecutivos
            while (Pos <= StrLen(Description)) and (Description[Pos] = ' ') do
                Pos += 1;
        end;

        exit('');
    end;

    local procedure ExtractCustomerNameFromDescription(Description: Text): Text[100]
    var
        UpperDesc: Text[250];
        Work: Text[250];
        UpperWork: Text[250];
        StartPos: Integer;
        EndPos: Integer;
        CandidateEnd: Integer;
    begin
        // Buscamos la palabra " CLIENTE "
        UpperDesc := UpperCase(Description);
        StartPos := StrPos(UpperDesc, ' CLIENTE ');
        if StartPos = 0 then
            exit('');

        // Nos movemos justo después de " CLIENTE "
        StartPos := StartPos + StrLen(' CLIENTE ');
        Work := CopyStr(Description, StartPos, MaxStrLen(Work));
        UpperWork := UpperCase(Work);

        EndPos := 0;

        // Función auxiliar mental:
        // "si encuentro una posición >0 y es menor que la que tenía, la uso como nueva EndPos"

        // ANTICIPO
        CandidateEnd := StrPos(UpperWork, ' ANTICIPO');
        if (CandidateEnd > 0) and ((EndPos = 0) or (CandidateEnd < EndPos)) then
            EndPos := CandidateEnd;

        // PAGO (con espacio delante y detrás para no pillar cosas raras)
        CandidateEnd := StrPos(UpperWork, ' PAGO ');
        if (CandidateEnd > 0) and ((EndPos = 0) or (CandidateEnd < EndPos)) then
            EndPos := CandidateEnd;

        // FACTURA
        CandidateEnd := StrPos(UpperWork, ' FACTURA ');
        if (CandidateEnd > 0) and ((EndPos = 0) or (CandidateEnd < EndPos)) then
            EndPos := CandidateEnd;

        // PROFORMA
        CandidateEnd := StrPos(UpperWork, ' PROFORMA ');
        if (CandidateEnd > 0) and ((EndPos = 0) or (CandidateEnd < EndPos)) then
            EndPos := CandidateEnd;

        // DEL (por si viene tipo "cliente XXX del 15/09/2025")
        CandidateEnd := StrPos(UpperWork, ' DEL ');
        if (CandidateEnd > 0) and ((EndPos = 0) or (CandidateEnd < EndPos)) then
            EndPos := CandidateEnd;

        // Si hemos encontrado alguna palabra clave, cortamos justo antes
        if EndPos > 0 then
            Work := CopyStr(Work, 1, EndPos - 1);

        // Quitamos solo espacios a izquierda y derecha (no puntos)
        Work := DelChr(Work, '<>', ' ');

        exit(CopyStr(Work, 1, 100));
    end;

    local procedure FindCustomerBySimilarName(CustName: Text): Code[20]
    var
        Cust: Record Customer;
        CleanName: Text[100];
        FirstWord: Text[50];
        SpacePos: Integer;
    begin
        if CustName = '' then
            exit('');

        // Limpiar espacios
        CleanName := DelChr(CustName, '<>', ' ');


        // 1) Intento exacto
        Cust.Reset();
        Cust.SetRange(Name, CleanName);
        if Cust.FindFirst() then
            exit(Cust."No.");

        // 2) Coger primera palabra (TAT, TATU, lo que venga)
        SpacePos := StrPos(CleanName, ' ');
        if SpacePos > 0 then
            FirstWord := CopyStr(CleanName, 1, SpacePos - 1)
        else
            FirstWord := CleanName;



        if StrLen(FirstWord) >= 3 then begin
            Cust.Reset();
            if Cust.FindSet() then
                repeat
                    // Comparamos en mayúsculas para que sea case-insensitive
                    if StrPos(UpperCase(Cust.Name), UpperCase(FirstWord)) > 0 then begin

                        exit(Cust."No.");
                    end;
                until Cust.Next() = 0;
        end;


        exit('');
    end;


    local procedure ExtractVendorNameFromDescription(Description: Text): Text[100]
    var
        StartPos: Integer;
        EndPosRel: Integer;
        EndPosAbs: Integer;
        NameText: Text[250];
    begin
        // Busca “proveedor ” en lugar de “cliente ”
        StartPos := StrPos(Description, 'proveedor ');
        if StartPos = 0 then
            exit('');

        StartPos := StartPos + StrLen('proveedor ');

        // Ejemplo: hasta “ factura”
        EndPosRel := StrPos(CopyStr(Description, StartPos), ' factura');
        if EndPosRel = 0 then
            exit(CopyStr(Description, StartPos, 100));

        EndPosAbs := StartPos + EndPosRel - 2;

        NameText := CopyStr(Description, StartPos, EndPosAbs - StartPos + 1);

        exit(CopyStr(NameText, 1, 100));
    end;

    local procedure FindVendorBySimilarName(VendName: Text): Code[20]

    var

        CleanName: Text[100];
        Vend: Record Vendor;
        FirstWord: Text[50];
        SpacePos: Integer;
    begin
        if VendName = '' then
            exit('');

        // Limpiar espacios
        CleanName := DelChr(VendName, '<>', ' ');


        // 1) Intento exacto
        Vend.Reset();
        Vend.SetRange(Name, CleanName);
        if Vend.FindFirst() then
            exit(Vend."No.");

        // 2) Coger primera palabra (TAT, TATU, lo que venga)
        SpacePos := StrPos(CleanName, ' ');
        if SpacePos > 0 then
            FirstWord := CopyStr(CleanName, 1, SpacePos - 1)
        else
            FirstWord := CleanName;



        if StrLen(FirstWord) >= 3 then begin
            Vend.Reset();
            if Vend.FindSet() then
                repeat
                    // Comparamos en mayúsculas para que sea case-insensitive
                    if StrPos(UpperCase(Vend.Name), UpperCase(FirstWord)) > 0 then begin

                        exit(Vend."No.");
                    end;
                until Vend.Next() = 0;
        end;


        exit('');
    end;

    var
        UseLambda: Boolean;
        RutaIA: Text;

    local procedure GetRutaIA(): Text
    var
        ApiGatewayBase: Text;
        NgrokBase: Text;
    begin
        // 🔹 Pones aquí la BASE de tu API Gateway (terminando SIN /)
        ApiGatewayBase := 'https://zdtejmfb19.execute-api.eu-north-1.amazonaws.com';

        // 🔹 Pones aquí la BASE de tu NGROK (también sin / final)
        NgrokBase := 'https://c065622a2617.ngrok-free.app';

        if UseLambda then
            exit(ApiGatewayBase)
        else
            exit(NgrokBase);
    end;






}

