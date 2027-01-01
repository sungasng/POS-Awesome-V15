<!-- eslint-disable vue/multi-word-component-names -->
<template>
	<div class="pa-0">
		<v-card
			class="selection mx-auto pa-1 my-0 mt-3 pos-themed-card"
			style="max-height: 68vh; height: 68vh"
		>
			<v-progress-linear
				:active="loading"
				:indeterminate="loading"
				absolute
				location="top"
				color="info"
			></v-progress-linear>
			<div ref="paymentContainer" class="overflow-y-auto pa-2" style="max-height: 67vh">
				<!-- Payment Summary (Paid, To Be Paid, Change) -->
				<!-- Sungas posa-0045: cash rounding is part of the payment terms. -->
				<v-alert
					v-if="invoice_doc"
					type="info"
					variant="tonal"
					density="compact"
					class="mx-1 mb-1 text-body-2"
					data-testid="cash-rounding-notice"
				>
					{{ __("Cash is rounded up to the nearest ₦100; no change is given and the rounded amount cannot be claimed. Ask the customer to pay by transfer or card to pay the exact amount.") }}
				</v-alert>
				<v-row v-if="invoice_doc" class="pa-1" dense>
					<v-col cols="7">
						<v-text-field
							variant="solo"
							color="primary"
							:label="frappe._('Paid Amount')"
							class="sleek-field pos-themed-input"
							hide-details
							v-model="total_payments_display"
							readonly
							:prefix="currencySymbol(invoice_doc.currency)"
							density="compact"
							@click="showPaidAmount"
						></v-text-field>
					</v-col>
					<v-col cols="5">
						<v-text-field
							variant="solo"
							color="primary"
							label="To Be Paid"
							class="sleek-field pos-themed-input"
							hide-details
							v-model="diff_payment_display"
							:prefix="currencySymbol(invoice_doc.currency)"
							density="compact"
							@focus="showDiffPayment"
							persistent-placeholder
						></v-text-field>
					</v-col>

					<!-- Paid Change (if applicable) -->
					<v-col cols="7" v-if="invoice_doc && change_due > 0 && !invoice_doc.is_return">
						<v-text-field
							variant="solo"
							color="primary"
							:label="frappe._('Paid Change')"
							class="sleek-field pos-themed-input"
							:model-value="formatCurrency(paid_change)"
							:prefix="currencySymbol(invoice_doc.currency)"
							:rules="paid_change_rules"
							density="compact"
							readonly
							type="text"
							@click="showPaidChange"
						></v-text-field>
					</v-col>

					<!-- Credit Change (if applicable) -->
					<v-col cols="5" v-if="invoice_doc && change_due > 0 && !invoice_doc.is_return">
						<v-text-field
							variant="solo"
							color="primary"
							:label="frappe._('Credit Change')"
							class="sleek-field pos-themed-input"
							:model-value="formatCurrency(Math.abs(credit_change))"
							:prefix="currencySymbol(invoice_doc.currency)"
							density="compact"
							type="text"
							@change="
								setFormatedCurrency(this, 'credit_change', null, false, $event);
								updateCreditChange(this.credit_change);
							"
						></v-text-field>
					</v-col>
				</v-row>

				<v-divider></v-divider>

				<!-- Payment Inputs (All Payment Methods) -->
				<div v-if="is_cashback && invoice_doc && Array.isArray(invoice_doc.payments)">
					<v-row class="payments pa-1" v-for="payment in invoice_doc.payments" :key="payment.name">
						<v-col cols="6" v-if="!is_mpesa_c2b_payment(payment)">
							<v-text-field
								density="compact"
								variant="solo"
								color="primary"
								:label="frappe._(payment.mode_of_payment)"
								class="sleek-field pos-themed-input"
								hide-details
								:model-value="formatCurrency(payment.amount)"
								@change="handlePaymentAmountChange(payment, $event)"
								:rules="[isNumber]"
								:prefix="currencySymbol(invoice_doc.currency)"
								@focus="set_rest_amount(payment.idx)"
								:readonly="invoice_doc.is_return"
							></v-text-field>
						</v-col>
						<v-col cols="6" v-if="!is_mpesa_c2b_payment(payment)">
							<v-btn
								block
								color="primary"
								theme="dark"
								class="payment-method-btn"
								@click="set_full_amount(payment.idx)"
							>
								{{ payment.mode_of_payment }}
							</v-btn>
						</v-col>

						<!-- Cash Denomination Buttons -->
						<v-col
							cols="12"
							v-if="
								payment.default === 1 &&
								isCashLikePayment(payment) &&
								getVisibleDenominations(payment).length
							"
							class="py-0 px-2 mt-n1 mb-2"
						>
							<div class="d-flex flex-wrap gap-2">
								<v-btn
									v-for="d in getVisibleDenominations(payment)"
									:key="d"
									size="x-small"
									class="mr-1 mb-1"
									color="secondary"
									variant="tonal"
									@click="setPaymentToDenomination(payment, d)"
								>
									{{ formatCurrency(d) }}
								</v-btn>
							</div>
						</v-col>

						<!-- M-Pesa Payment Button (if payment is M-Pesa) -->
						<v-col cols="12" v-if="is_mpesa_c2b_payment(payment)" class="pl-3">
							<v-btn block color="success" theme="dark" @click="mpesa_c2b_dialog(payment)">
								{{ __("Get Payments") }} {{ payment.mode_of_payment }}
							</v-btn>
						</v-col>

						<!-- Request Payment for Phone Type -->
						<v-col
							cols="3"
							v-if="payment.type === 'Phone' && payment.amount > 0 && request_payment_field"
							class="pl-1"
						>
							<v-btn
								block
								color="success"
								theme="dark"
								:disabled="payment.amount === 0"
								@click="request_payment(payment)"
							>
								{{ __("Request") }}
							</v-btn>
						</v-col>
					</v-row>
				</div>
				<!-- Sungas posa-0056: transfer reference -- pop-up when a transfer amount is entered; chip to reopen -->
				<v-row class="pa-1" align="center" v-if="sungasHasTransfer" data-testid="pos-transfer-ref-row">
					<v-col cols="12">
						<v-btn
							variant="tonal"
							color="primary"
							prepend-icon="mdi-bank-transfer-in"
							block
							@click="sungas_transfer_dialog = true"
							data-testid="pos-transfer-ref-open"
						>
							{{
								invoice_doc.sungas_transfer_ref || invoice_doc.sungas_payer_name
									? __("Transfer ref: {0}", [invoice_doc.sungas_transfer_ref || invoice_doc.sungas_payer_name])
									: __("Add transfer reference")
							}}
						</v-btn>
					</v-col>
				</v-row>

				<!-- Loyalty Points Redemption -->
				<v-row
					class="payments pa-1"
					v-if="invoice_doc && available_points_amount > 0 && !invoice_doc.is_return"
				>
					<v-col cols="7">
						<v-text-field
							density="compact"
							variant="solo"
							color="primary"
							:label="frappe._('Redeem Loyalty Points')"
							class="sleek-field pos-themed-input"
							hide-details
							:model-value="formatCurrency(loyalty_amount)"
							type="text"
							@change="setFormatedCurrency(this, 'loyalty_amount', null, false, $event)"
							:prefix="currencySymbol(invoice_doc.currency)"
						></v-text-field>
					</v-col>
					<v-col cols="5">
						<v-text-field
							density="compact"
							variant="solo"
							color="primary"
							:label="
								frappe._('You can redeem up to') +
								(customer_info.loyalty_points ? ` (${customer_info.loyalty_points} pts)` : '')
							"
							class="sleek-field pos-themed-input"
							hide-details
							:model-value="formatFloat(available_points_amount)"
							:prefix="currencySymbol(invoice_doc.currency)"
							readonly
						></v-text-field>
					</v-col>
				</v-row>

				<!-- Customer Credit Redemption -->
				<v-row
					class="payments pa-1"
					v-if="
						invoice_doc &&
						available_customer_credit > 0 &&
						!invoice_doc.is_return &&
						redeem_customer_credit
					"
				>
					<v-col cols="7">
						<v-text-field
							density="compact"
							variant="solo"
							color="primary"
							:label="frappe._('Redeemed Customer Credit')"
							class="sleek-field pos-themed-input"
							hide-details
							:model-value="formatCurrency(redeemed_customer_credit)"
							type="text"
							@change="
								setFormatedCurrency(this, 'redeemed_customer_credit', null, false, $event)
							"
							:prefix="currencySymbol(invoice_doc.currency)"
							readonly
						></v-text-field>
					</v-col>
					<v-col cols="5">
						<v-text-field
							density="compact"
							variant="solo"
							color="primary"
							:label="frappe._('You can redeem credit up to')"
							class="sleek-field pos-themed-input"
							hide-details
							:model-value="formatCurrency(available_customer_credit)"
							:prefix="currencySymbol(invoice_doc.currency)"
							readonly
						></v-text-field>
					</v-col>
				</v-row>

				<v-divider></v-divider>

				<!-- Invoice Totals (Net, Tax, Total, Discount, Grand, Rounded) -->
				<v-row v-if="invoice_doc" class="pa-1">
					<v-col cols="6">
						<v-text-field
							density="compact"
							variant="solo"
							color="primary"
							:label="frappe._('Net Total')"
							class="sleek-field pos-themed-input"
							:model-value="formatCurrency(invoice_doc.net_total, displayCurrency)"
							readonly
							:prefix="currencySymbol()"
							persistent-placeholder
						></v-text-field>
					</v-col>
					<v-col cols="6">
						<v-text-field
							density="compact"
							variant="solo"
							color="primary"
							:label="frappe._('Tax and Charges')"
							class="sleek-field pos-themed-input"
							hide-details
							:model-value="
								formatCurrency(invoice_doc.total_taxes_and_charges, displayCurrency)
							"
							readonly
							:prefix="currencySymbol()"
							persistent-placeholder
						></v-text-field>
					</v-col>
					<v-col cols="6">
						<v-text-field
							density="compact"
							variant="solo"
							color="primary"
							:label="frappe._('Total Amount')"
							class="sleek-field pos-themed-input"
							hide-details
							:model-value="formatCurrency(invoice_doc.total, displayCurrency)"
							readonly
							:prefix="currencySymbol()"
							persistent-placeholder
						></v-text-field>
					</v-col>
					<v-col cols="6">
						<v-text-field
							density="compact"
							variant="solo"
							color="primary"
							:label="diff_label"
							class="sleek-field pos-themed-input"
							hide-details
							:model-value="
								formatCurrency(
									diff_payment < 0 ? -diff_payment : diff_payment,
									displayCurrency,
								)
							"
							readonly
							:prefix="currencySymbol()"
							persistent-placeholder
						></v-text-field>
					</v-col>
					<v-col cols="6">
						<v-text-field
							density="compact"
							variant="solo"
							color="primary"
							:label="frappe._('Discount Amount')"
							class="sleek-field pos-themed-input"
							hide-details
							:model-value="formatCurrency(invoice_doc.discount_amount)"
							readonly
							:prefix="currencySymbol(invoice_doc.currency)"
							persistent-placeholder
						></v-text-field>
					</v-col>
					<v-col cols="6">
						<v-text-field
							density="compact"
							variant="solo"
							color="primary"
							:label="frappe._('Grand Total')"
							class="sleek-field pos-themed-input"
							hide-details
							:model-value="formatCurrency(invoice_doc.grand_total)"
							readonly
							:prefix="currencySymbol(invoice_doc.currency)"
							persistent-placeholder
						></v-text-field>
					</v-col>
					<v-col v-if="invoice_doc && invoice_doc.rounded_total" cols="6">
						<v-text-field
							density="compact"
							variant="solo"
							color="primary"
							:label="frappe._('Rounded Total')"
							class="sleek-field pos-themed-input"
							hide-details
							:model-value="formatCurrency(invoice_doc.rounded_total)"
							readonly
							:prefix="currencySymbol(invoice_doc.currency)"
							persistent-placeholder
						></v-text-field>
					</v-col>

					<!-- Delivery Date and Address (if applicable) -->
					<v-col cols="6" v-if="pos_profile.posa_allow_sales_order && invoiceType === 'Order'">
						<VueDatePicker
							v-model="new_delivery_date"
							model-type="format"
							format="dd-MM-yyyy"
							:min-date="new Date()"
							auto-apply
							class="sleek-field pos-themed-input"
							@update:model-value="update_delivery_date()"
						/>
					</v-col>
					<v-col cols="6" v-if="returnValidityEnabled && invoice_doc && !invoice_doc.is_return">
						<VueDatePicker
							v-model="return_valid_upto_date"
							model-type="format"
							format="dd-MM-yyyy"
							:min-date="returnValidityMinDate"
							:enable-time-picker="false"
							auto-apply
							class="sleek-field pos-themed-input"
							:placeholder="frappe._('Return Valid Until')"
							@update:model-value="updateReturnValidUpto"
						/>
					</v-col>
					<!-- Shipping Address Selection (if delivery date is set) -->
					<v-col cols="12" v-if="invoice_doc && invoice_doc.posa_delivery_date">
						<v-autocomplete
							density="compact"
							clearable
							auto-select-first
							variant="solo"
							color="primary"
							:label="frappe._('Address')"
							v-model="invoice_doc.shipping_address_name"
							:items="addresses"
							item-title="display_title"
							item-value="name"
							class="sleek-field pos-themed-input"
							:no-data-text="__('Address not found')"
							hide-details
							:customFilter="addressFilter"
							append-icon="mdi-plus"
							@click:append="new_address"
						>
							<template v-slot:item="{ props, item }">
								<v-list-item v-bind="props">
									<v-list-item-title class="text-primary text-subtitle-1">
										<div
											v-html="
												(item?.raw && item.raw.address_title) || item.address_title
											"
										></div>
									</v-list-item-title>
									<v-list-item-subtitle>
										<div
											v-html="
												(item?.raw && item.raw.address_line1) || item.address_line1
											"
										></div>
									</v-list-item-subtitle>
									<v-list-item-subtitle
										v-if="(item?.raw && item.raw.address_line2) || item.address_line2"
									>
										<div
											v-html="
												(item?.raw && item.raw.address_line2) || item.address_line2
											"
										></div>
									</v-list-item-subtitle>
									<v-list-item-subtitle v-if="(item?.raw && item.raw.city) || item.city">
										<div v-html="(item?.raw && item.raw.city) || item.city"></div>
									</v-list-item-subtitle>
									<v-list-item-subtitle v-if="(item?.raw && item.raw.state) || item.state">
										<div v-html="(item?.raw && item.raw.state) || item.state"></div>
									</v-list-item-subtitle>
									<v-list-item-subtitle
										v-if="(item?.raw && item.raw.country) || item.country"
									>
										<div v-html="(item?.raw && item.raw.country) || item.country"></div>
									</v-list-item-subtitle>
									<v-list-item-subtitle
										v-if="(item?.raw && item.raw.mobile_no) || item.mobile_no"
									>
										<div
											v-html="(item?.raw && item.raw.mobile_no) || item.mobile_no"
										></div>
									</v-list-item-subtitle>
									<v-list-item-subtitle
										v-if="(item?.raw && item.raw.address_type) || item.address_type"
									>
										<div
											v-html="(item?.raw && item.raw.address_type) || item.address_type"
										></div>
									</v-list-item-subtitle>
								</v-list-item>
							</template>
						</v-autocomplete>
					</v-col>

					<!-- Additional Notes (if enabled in POS profile) -->
					<v-col cols="12" v-if="pos_profile.posa_display_additional_notes">
						<v-textarea
							class="pa-0 sleek-field"
							variant="solo"
							density="compact"
							clearable
							color="primary"
							auto-grow
							rows="2"
							:label="frappe._('Additional Notes')"
							v-model="invoice_doc.posa_notes"
						></v-textarea>
					</v-col>
					<v-col cols="12" md="6" v-if="pos_profile.posa_display_authorization_code">
						<v-text-field
							class="sleek-field pos-themed-input"
							variant="solo"
							density="compact"
							clearable
							color="primary"
							:label="frappe._('Authorization Code')"
							v-model="invoice_doc.posa_authorization_code"
							hide-details
							autocomplete="off"
							maxlength="32"
						></v-text-field>
					</v-col>
				</v-row>

				<!-- Customer Purchase Order (if enabled in POS profile) -->
				<div v-if="pos_profile.posa_allow_customer_purchase_order">
					<v-divider></v-divider>
					<v-row class="pa-1" justify="center" align="start">
						<v-col cols="6">
							<v-text-field
								v-model="invoice_doc.po_no"
								:label="frappe._('Purchase Order')"
								variant="solo"
								density="compact"
								class="sleek-field pos-themed-input"
								clearable
								color="primary"
								hide-details
							></v-text-field>
						</v-col>
						<v-col cols="6">
							<VueDatePicker
								v-model="new_po_date"
								model-type="format"
								format="dd-MM-yyyy"
								:min-date="new Date()"
								auto-apply
								class="sleek-field pos-themed-input"
								@update:model-value="update_po_date()"
							/>
							<v-text-field
								v-model="invoice_doc.po_date"
								:label="frappe._('Purchase Order Date')"
								readonly
								variant="solo"
								density="compact"
								hide-details
								color="primary"
							></v-text-field>
						</v-col>
					</v-row>
				</div>

				<v-divider></v-divider>

				<!-- Switches for Write Off and Credit Sale -->
				<v-row class="pa-1" align="start" no-gutters>
					<v-col
						cols="6"
						v-if="
							invoice_doc &&
							pos_profile.posa_allow_write_off_change &&
							credit_change > 0 &&
							!invoice_doc.is_return
						"
					>
						<v-switch
							v-model="is_write_off_change"
							flat
							:label="frappe._('Write Off Difference Amount')"
							class="my-0 pa-1"
						></v-switch>
					</v-col>
					<v-col cols="12" v-if="invoice_doc && !invoice_doc.is_return">
						<v-text-field
							density="compact"
							variant="outlined"
							v-model="sungas_receipt_email"
							:label="frappe._('Email receipt to (optional)')"
							prepend-inner-icon="mdi-email-outline"
							hide-details
							clearable
							data-testid="pos-receipt-email"
						></v-text-field>
					</v-col>
					<v-col
						cols="6"
						v-if="invoice_doc && pos_profile.posa_allow_credit_sale && !invoice_doc.is_return"
					>
						<v-switch v-model="is_credit_sale" :label="frappe._('Credit Sale?')"></v-switch>
					</v-col>
					<v-col cols="6" v-if="invoice_doc && invoice_doc.is_return && pos_profile.use_cashback">
						<v-switch
							v-model="is_cashback"
							flat
							:label="frappe._('Cashback?')"
							class="my-0 pa-1"
						></v-switch>
					</v-col>
					<v-col cols="6" v-if="invoice_doc && invoice_doc.is_return">
						<v-switch
							v-model="is_credit_return"
							flat
							:label="frappe._('Credit Return?')"
							class="my-0 pa-1"
						></v-switch>
					</v-col>
					<v-col cols="6" v-if="is_credit_sale">
						<VueDatePicker
							v-model="new_credit_due_date"
							model-type="format"
							format="dd-MM-yyyy"
							:min-date="new Date()"
							auto-apply
							class="sleek-field pos-themed-input"
							@update:model-value="update_credit_due_date()"
						/>
						<v-text-field
							class="mt-2 sleek-field"
							density="compact"
							variant="solo"
							type="number"
							min="0"
							max="365"
							v-model.number="credit_due_days"
							:label="frappe._('Days until due')"
							hide-details
							@change="applyDuePreset(credit_due_days)"
						></v-text-field>
						<div class="mt-1">
							<v-chip
								v-for="d in credit_due_presets"
								:key="d"
								size="small"
								class="ma-1"
								variant="solo"
								color="primary"
								@click="applyDuePreset(d)"
							>
								{{ d }} {{ frappe._("days") }}
							</v-chip>
						</div>
					</v-col>
					<v-col
						cols="6"
						v-if="invoice_doc && !invoice_doc.is_return && pos_profile.use_customer_credit"
					>
						<v-switch
							v-model="redeem_customer_credit"
							flat
							:label="frappe._('Use Customer Credit')"
							class="my-0 pa-1"
							@update:model-value="get_available_credit(redeem_customer_credit)"
						></v-switch>
					</v-col>
				</v-row>

				<!-- Customer Credit Details -->
				<div
					v-if="
						invoice_doc &&
						available_customer_credit > 0 &&
						!invoice_doc.is_return &&
						redeem_customer_credit
					"
				>
					<v-row v-for="(row, idx) in customer_credit_dict" :key="idx">
						<v-col cols="4">
							<div class="pa-2 py-3">{{ creditSourceLabel(row) }}</div>
						</v-col>
						<v-col cols="4">
							<v-text-field
								density="compact"
								variant="solo"
								color="primary"
								:label="frappe._('Available Credit')"
								class="sleek-field pos-themed-input"
								hide-details
								:model-value="formatCurrency(row.total_credit)"
								readonly
								:prefix="currencySymbol(invoice_doc.currency)"
							></v-text-field>
						</v-col>
						<v-col cols="4">
							<v-text-field
								density="compact"
								variant="solo"
								color="primary"
								:label="frappe._('Redeem Credit')"
								class="sleek-field pos-themed-input"
								hide-details
								type="text"
								:model-value="formatCurrency(row.credit_to_redeem)"
								@change="setFormatedCurrency(row, 'credit_to_redeem', null, false, $event)"
								:prefix="currencySymbol(invoice_doc.currency)"
							></v-text-field>
						</v-col>
					</v-row>
				</div>

				<v-divider></v-divider>

				<!-- Sales Person Selection -->
				<v-row class="pb-0 mb-2" align="start">
					<v-col cols="12">
						<p v-if="sales_persons && sales_persons.length > 0" class="mt-1 mb-1 text-subtitle-2">
							{{ sales_persons.length }} sales persons found
						</p>
						<p v-else class="mt-1 mb-1 text-subtitle-2 text-red">No sales persons found</p>
						<v-select
							density="compact"
							clearable
							variant="solo"
							color="primary"
							:label="frappe._('Sales Person')"
							v-model="sales_person"
							:items="sales_persons"
							item-title="title"
							item-value="value"
							class="sleek-field pos-themed-input"
							:no-data-text="__('Sales Person not found')"
							hide-details
							:disabled="readonly"
						></v-select>
					</v-col>
				</v-row>
				<!-- Print Format Selection -->
				<v-row class="pb-0 mb-2" align="start">
					<v-col cols="12">
						<v-select
							density="compact"
							clearable
							variant="solo"
							color="primary"
							:label="frappe._('Print Format')"
							v-model="print_format"
							:items="print_formats"
							class="sleek-field pos-themed-input"
							:no-data-text="__('No Print Formats Found')"
							hide-details
						></v-select>
					</v-col>
				</v-row>
			</div>
		</v-card>

		<!-- Action Buttons -->
		<v-card flat class="cards mb-0 mt-3 pa-0">
			<v-row align="start" no-gutters>
				<v-col cols="6">
					<v-btn
						ref="submitButton"
						block
						size="large"
						color="primary"
						theme="dark"
						class="submit-btn"
						@click="submit"
						:loading="loading"
						:disabled="loading || vaildatPayment"
						:class="{ 'submit-highlight': highlightSubmit }"
					>
						{{ __("Submit") }}
					</v-btn>
				</v-col>
				<v-col cols="6" class="pl-1">
					<v-btn
						block
						size="large"
						color="success"
						theme="dark"
						@click="submit(undefined, false, true)"
						:loading="loading"
						:disabled="loading || vaildatPayment"
					>
						{{ __("Submit & Print") }}
					</v-btn>
				</v-col>
				<v-col cols="12">
					<v-btn
						block
						class="mt-2 pa-1"
						size="large"
						color="error"
						theme="dark"
						@click="back_to_invoice"
					>
						{{ __("Cancel Payment") }}
					</v-btn>
				</v-col>
			</v-row>
		</v-card>
		<!-- Custom Days Dialog -->
		<v-dialog v-model="custom_days_dialog" max-width="300px">
			<v-card>
				<v-card-title class="text-h6">
					{{ __("Custom Due Days") }}
				</v-card-title>
				<v-card-text class="pa-0">
					<v-container>
						<v-text-field
							density="compact"
							variant="solo"
							type="number"
							min="0"
							max="365"
							class="sleek-field pos-themed-input"
							v-model.number="custom_days_value"
							:label="frappe._('Days')"
							hide-details
						></v-text-field>
					</v-container>
				</v-card-text>
				<v-card-actions>
					<v-spacer></v-spacer>
					<v-btn color="error" theme="dark" @click="custom_days_dialog = false">
						{{ __("Close") }}
					</v-btn>
					<v-btn color="primary" theme="dark" @click="applyCustomDays">
						{{ __("Apply") }}
					</v-btn>
				</v-card-actions>
			</v-card>
		</v-dialog>

		<!-- Phone Payment Dialog -->
		<v-dialog v-model="sungas_transfer_dialog" max-width="460px" data-testid="pos-transfer-ref-dialog">
			<v-card>
				<v-card-title>
					<span class="text-h6 text-primary">{{ __("Transfer reference") }}</span>
				</v-card-title>
				<v-card-text class="pt-2">
					<p class="text-body-2 mb-3">
						{{ __("From the customer's transfer receipt: the last 6 digits of the Session ID, or the payer's name if there is no Session ID.") }}
					</p>
					<v-row>
						<v-col cols="12">
							<v-text-field
								density="compact"
								variant="outlined"
								v-model="invoice_doc.sungas_transfer_ref"
								:label="frappe._('Transfer: last 6 digits of Session ID')"
								:hint="frappe._('From the customer\'s transfer receipt')"
								persistent-hint
								inputmode="numeric"
								maxlength="6"
								:rules="[(v) => !v || /^\d{6}$/.test(v) || frappe._('6 digits')]"
								@update:model-value="(v) => (invoice_doc.sungas_transfer_ref = (v || '').replace(/\D/g, '').slice(0, 6))"
								prepend-inner-icon="mdi-bank-transfer-in"
								clearable
								data-testid="pos-transfer-ref"
							></v-text-field>
						</v-col>
						<v-col cols="12">
							<v-text-field
								density="compact"
								variant="outlined"
								v-model="invoice_doc.sungas_payer_name"
								:label="frappe._('Transfer: payer name')"
								:hint="frappe._('If there is no Session ID')"
								persistent-hint
								maxlength="140"
								prepend-inner-icon="mdi-account-outline"
								clearable
								data-testid="pos-transfer-payer"
							></v-text-field>
						</v-col>
					</v-row>
				</v-card-text>
				<v-card-actions>
					<v-spacer></v-spacer>
					<v-btn variant="text" @click="sungas_transfer_dialog = false" data-testid="pos-transfer-ref-skip">
						{{ __("Skip") }}
					</v-btn>
					<v-btn color="primary" theme="dark" @click="sungas_transfer_dialog = false" data-testid="pos-transfer-ref-save">
						{{ __("Save") }}
					</v-btn>
				</v-card-actions>
			</v-card>
		</v-dialog>
		<v-dialog v-model="phone_dialog" max-width="400px">
			<v-card>
				<v-card-title>
					<span class="text-h5 text-primary">{{ __("Confirm Mobile Number") }}</span>
				</v-card-title>
				<v-card-text class="pa-0">
					<v-container>
						<v-text-field
							density="compact"
							variant="solo"
							color="primary"
							:label="frappe._('Mobile Number')"
							class="sleek-field pos-themed-input"
							hide-details
							v-model="invoice_doc.contact_mobile"
							type="number"
						></v-text-field>
					</v-container>
				</v-card-text>
				<v-card-actions>
					<v-spacer></v-spacer>
					<v-btn color="error" theme="dark" @click="phone_dialog = false">
						{{ __("Close") }}
					</v-btn>
					<v-btn color="primary" theme="dark" @click="request_payment">
						{{ __("Request") }}
					</v-btn>
				</v-card-actions>
			</v-card>
		</v-dialog>
	</div>
</template>

<script>
/* global frappe, __, get_currency_symbol */
// Importing format mixin for currency and utility functions
import format, { formatUtils } from "../../format";
import { getSmartTenderSuggestions } from "../../../utils/smartTender.js";
import {
	saveOfflineInvoice,
	syncOfflineInvoices,
	getPendingOfflineInvoiceCount,
	isOffline,
	getSalesPersonsStorage,
	setSalesPersonsStorage,
	updateLocalStock,
} from "../../../offline/index.js";

import renderOfflineInvoiceHTML from "../../../offline_print_template";
import {
	appendDebugPrintParam,
	isDebugPrintEnabled,
	silentPrint,
	watchPrintWindow,
} from "../../plugins/print.js";
import { useInvoiceStore } from "../../stores/invoiceStore.js";
import { useCustomersStore } from "../../stores/customersStore.js";
import { storeToRefs } from "pinia";
import stockCoordinator from "../../utils/stockCoordinator.js";
import { parseBooleanSetting } from "../../utils/stock.js";

export default {
	// Using format mixin for shared formatting methods
	mixins: [format],
	setup() {
		const invoiceStore = useInvoiceStore();
		const customersStore = useCustomersStore();
		const { selectedCustomer, customerInfo } = storeToRefs(customersStore);
		return { invoiceStore, selectedCustomer, customerInfoFromStore: customerInfo };
	},
	data() {
		return {
			loading: false, // UI loading state
			pos_profile: "", // POS profile settings
			pos_settings: {}, // POS settings
			stock_settings: "", // Stock settings
			invoiceType: "Invoice", // Type of invoice
			is_return: false, // Is this a return invoice?
			loyalty_amount: 0, // Loyalty points to redeem
			redeemed_customer_credit: 0, // Customer credit to redeem
			credit_change: 0, // Change to be given as credit
			paid_change: 0, // Change to be given as paid
			is_credit_sale: false, // Is this a credit sale?
			is_write_off_change: false, // Write-off for change enabled
			is_cashback: true, // Cashback enabled
			is_credit_return: false, // Is this a credit return?
			redeem_customer_credit: false, // Redeem customer credit?
			customer_credit_dict: [], // List of available customer credits
			paid_change_rules: [], // Validation rules for paid change
			phone_dialog: false, // Show phone payment dialog
			custom_days_dialog: false, // Show custom days dialog
			custom_days_value: null, // Custom days entry
			new_delivery_date: null, // New delivery date value
			new_po_date: null, // New PO date value
			new_credit_due_date: null, // New credit due date value
			credit_due_days: null, // Number of days until due
			credit_due_presets: [7, 14, 30], // Preset options for due days
			return_valid_upto_date: null, // Return valid until display date
			customer_info: "", // Customer info
			sungas_receipt_email: "",
			sungas_transfer_dialog: false,
			sungas_transfer_asked: false,
			mpesa_modes: [], // List of available M-Pesa modes
			sales_persons: [], // List of sales persons
			sales_person: "", // Selected sales person
			print_formats: [], // List of print formats
			print_format: "", // Selected print format
			addresses: [], // List of customer addresses
			is_user_editing_paid_change: false, // User interaction flag
			highlightSubmit: false, // Highlight state for submit button
			last_payment_change_was_cash: null, // Track last edited payment type
			backgroundStatusCheck: null,
			paymentVisible: false,
			_shortcutHandlers: {},
		};
	},
	computed: {
		// Sungas posa-0054: show the transfer reference boxes while a transfer payment has an amount
		sungasHasTransfer() {
			const rows = (this.invoice_doc && this.invoice_doc.payments) || [];
			return (
				!!this.invoice_doc &&
				!this.invoice_doc.is_return &&
				rows.some(
					(p) =>
						Number(p.amount) > 0 &&
						/transfer|bank|virtual|ussd/i.test(p.mode_of_payment || "") &&
						!/card|pos|terminal/i.test(p.mode_of_payment || ""),
				)
			);
		},
		invoice_doc: {
			get() {
				return this.invoiceStore.invoiceDoc;
			},
			set(value) {
				this.invoiceStore.setInvoiceDoc(value);
			},
		},
		// Get currency symbol for given or current currency
		currencySymbol() {
			return (currency) => {
				const fallbackCurrency = this.invoice_doc ? this.invoice_doc.currency : undefined;
				return get_currency_symbol(currency || fallbackCurrency);
			};
		},
		// Display currency for invoice
		displayCurrency() {
			return this.invoice_doc ? this.invoice_doc.currency : "";
		},
		blockSaleBeyondAvailableQty() {
			if (["Order", "Quotation"].includes(this.invoiceType)) {
				return false;
			}
			return parseBooleanSetting(this.pos_profile?.posa_block_sale_beyond_available_qty);
		},
		// Performance: normalize payment amounts once per reactive update to avoid repeated parsing
		// across totals, change calculations, and denomination rendering (cuts ~3 O(n) scans per render).
		paymentAmountSummary() {
			const payments = Array.isArray(this.invoice_doc?.payments) ? this.invoice_doc.payments : [];
			let total = 0;
			const amountByPayment = new Map();

			payments.forEach((payment) => {
				const amount = parseFloat(formatUtils.fromArabicNumerals(String(payment?.amount))) || 0;
				amountByPayment.set(payment, amount);
				total += amount;
			});

			return {
				payments,
				amountByPayment,
				total: this.flt(total, this.currency_precision),
			};
		},
		// Calculate total payments (all methods, loyalty, credit)
		total_payments() {
			let total = this.paymentAmountSummary.total;

			// Add loyalty amount (convert if needed)
			const doc = this.invoice_doc;

			if (this.loyalty_amount && doc) {
				// Loyalty points are stored in base currency (PKR)
				if (doc.currency && doc.currency !== this.pos_profile.currency) {
					// Convert to selected currency (e.g. USD) by dividing
					total += this.flt(
						this.loyalty_amount / (doc.conversion_rate || 1),
						this.currency_precision,
					);
				} else {
					total += parseFloat(formatUtils.fromArabicNumerals(String(this.loyalty_amount))) || 0;
				}
			}

			// Add redeemed customer credit (convert if needed)
			if (this.redeemed_customer_credit && doc) {
				// Customer credit is stored in base currency (PKR)
				if (doc.currency && doc.currency !== this.pos_profile.currency) {
					// Convert to selected currency (e.g. USD) by dividing
					total += this.flt(
						this.redeemed_customer_credit / (doc.conversion_rate || 1),
						this.currency_precision,
					);
				} else {
					total +=
						parseFloat(formatUtils.fromArabicNumerals(String(this.redeemed_customer_credit))) ||
						0;
				}
			}

			return this.flt(total, this.currency_precision);
		},

		// Calculate difference between invoice total and payments
		diff_payment() {
			if (!this.invoice_doc) return 0;

			// For multi-currency, use grand_total instead of rounded_total
			let invoice_total;
			if (
				this.pos_profile.posa_allow_multi_currency &&
				this.invoice_doc.currency !== this.pos_profile.currency
			) {
				invoice_total = this.flt(this.invoice_doc.grand_total, this.currency_precision);
			} else {
				invoice_total = this.flt(
					this.invoice_doc.rounded_total || this.invoice_doc.grand_total,
					this.currency_precision,
				);
			}

			// Calculate difference (all amounts are in selected currency)
			let diff = this.flt(invoice_total - this.total_payments, this.currency_precision);

			// For returns, ensure difference is not negative
			if (this.invoice_doc.is_return) {
				return diff >= 0 ? diff : 0;
			}

			return diff;
		},

		// Calculate change to be given back to customer
		change_due() {
			if (!this.invoice_doc) {
				return 0;
			}

			// For multi-currency, use grand_total instead of rounded_total
			let invoice_total;
			if (
				this.pos_profile.posa_allow_multi_currency &&
				this.invoice_doc.currency !== this.pos_profile.currency
			) {
				invoice_total = this.flt(this.invoice_doc.grand_total, this.currency_precision);
			} else {
				invoice_total = this.flt(
					this.invoice_doc.rounded_total || this.invoice_doc.grand_total,
					this.currency_precision,
				);
			}

			// Calculate change (all amounts are in selected currency)
			let change = this.flt(this.total_payments - invoice_total, this.currency_precision);

			// Ensure change is not negative
			return change > 0 ? change : 0;
		},

		shouldAutoApplyCreditChange() {
			if (!this.invoice_doc || this.invoice_doc.is_return) {
				return false;
			}

			if (this.change_due <= 0) {
				return false;
			}

			const { payments, amountByPayment } = this.paymentAmountSummary;
			const totals = payments.reduce(
				(accumulator, payment) => {
					if (!payment) {
						return accumulator;
					}

					const amount = this.flt(amountByPayment.get(payment) || 0, this.currency_precision);

					if (this.isCashLikePayment(payment)) {
						accumulator.cash += amount;
					} else {
						accumulator.nonCash += amount;
					}

					return accumulator;
				},
				{ cash: 0, nonCash: 0 },
			);

			return totals.nonCash > 0 && totals.cash === 0;
		},

		// Label for the difference field (To Be Paid/Change)
		diff_label() {
			return this.diff_payment > 0
				? `To Be Paid (${this.displayCurrency})`
				: `Change (${this.displayCurrency})`;
		},
		// Display formatted total payments
		total_payments_display() {
			return this.formatCurrency(this.total_payments, this.displayCurrency);
		},
		// Display formatted difference payment
		diff_payment_display() {
			const value = this.diff_payment < 0 ? -this.diff_payment : this.diff_payment;
			return this.formatCurrency(value, this.displayCurrency);
		},
		// Calculate available loyalty points amount in selected currency
		available_points_amount() {
			let amount = 0;
			const doc = this.invoice_doc;

			if (this.customer_info.loyalty_points && doc) {
				// Convert loyalty points to amount in base currency (PKR)
				amount = this.customer_info.loyalty_points * this.customer_info.conversion_factor;

				// Convert to selected currency if needed
				if (doc.currency !== this.pos_profile.currency) {
					// Convert PKR to USD by dividing
					amount = this.flt(amount / (doc.conversion_rate || 1), this.currency_precision);
				}
			}
			return amount;
		},
		// Calculate total available customer credit
		available_customer_credit() {
			return this.customer_credit_dict.reduce((total, row) => total + this.flt(row.total_credit), 0);
		},
		// Validate if payment can be submitted
		vaildatPayment() {
			if (!this.pos_profile.posa_allow_sales_order) {
				return false;
			}

			if (this.invoiceType !== "Order") {
				return false;
			}

			const doc = this.invoice_doc;
			return !doc || !doc.posa_delivery_date;
		},
		// Should request payment field be shown?
		request_payment_field() {
			return (
				this.pos_settings?.invoice_fields?.some(
					(el) => el.fieldtype === "Button" && el.fieldname === "request_for_payment",
				) || false
			);
		},
		returnValidityEnabled() {
			return Boolean(
				this.pos_profile?.posa_enable_return_validity ||
					this.pos_settings?.posa_enable_return_validity,
			);
		},
		returnValidityMinDate() {
			const postingDate = this.invoice_doc?.posting_date || frappe.datetime?.nowdate?.();
			if (!postingDate) {
				return new Date();
			}
			const parsed = new Date(postingDate);
			if (Number.isNaN(parsed.getTime())) {
				return new Date();
			}
			return parsed;
		},
	},
	watch: {
		// Sungas posa-0056: ask once for the transfer reference when a transfer amount is entered
		sungasHasTransfer(v) {
			if (!v) {
				this.sungas_transfer_asked = false;
				return;
			}
			const d = this.invoice_doc || {};
			if (!this.sungas_transfer_asked && !d.sungas_transfer_ref && !d.sungas_payer_name) {
				this.sungas_transfer_asked = true;
				this.sungas_transfer_dialog = true;
			}
		},
		// Sungas Phase-5: bulletproof watcher that re-applies LPG cash overage
		// whenever invoice_doc.payments mutates. This catches all async resets
		// (e.g. reload_invoice -> load_invoice -> get_payments) that would
		// otherwise revert the default cash payment back to subtotal.
		"invoice_doc.payments": {
			deep: true,
			handler() {
				if (!this.paymentVisible) return;
				if (!this.invoice_doc || !Array.isArray(this.invoice_doc.payments)) return;
				const stash = this.invoiceStore?.lpgTypedCash;
				if (!stash || !stash.size) return;

				// Recompute overage from the Pinia stash + current items so we
				// know what rounded_total / default cash amount SHOULD be.
				let totalOverage = 0;
				for (const row of this.invoice_doc.items || []) {
					const qty = Number(row.qty) || 0;
					const rate = Number(row.rate) || 0;
					const goods = qty * rate;
					if (rate <= 0) continue;
					const typed = Number(stash.get(row.item_code)) || 0;
					if (typed > 0) {
						const diff = typed - goods;
						if (diff > 0.01 && diff <= rate) {
							totalOverage += diff;
							row.posa_amount_due = typed;
						}
					}
				}
				totalOverage = Math.round(totalOverage * 100) / 100;
				if (totalOverage < 0.01) return;

				const grand = Number(this.invoice_doc.grand_total) || 0;
				const target = Math.round((grand + totalOverage) * 100) / 100;
				// Sync rounding fields.
				if (Math.abs((this.invoice_doc.rounding_adjustment || 0) - totalOverage) > 0.01) {
					this.invoice_doc.rounding_adjustment = totalOverage;
				}
				if (Math.abs((this.invoice_doc.rounded_total || 0) - target) > 0.01) {
					this.invoice_doc.rounded_total = target;
					if (this.invoice_doc.base_rounded_total !== undefined) {
						this.invoice_doc.base_rounded_total = target;
					}
				}

				const defaultCash = this.invoice_doc.payments.find(
					(p) => p && p.default === 1 &&
						String(p.mode_of_payment || "").toLowerCase().includes("cash"),
				);
				if (!defaultCash) return;
				const current = Number(defaultCash.amount) || 0;
				if (current < target - 0.01) {
					defaultCash.amount = target;
					if (defaultCash.base_amount !== undefined) {
						defaultCash.base_amount = target;
					}
					console.log("[LPG-Overage] watcher re-applied", {
						from: current,
						to: target,
					});
				}
			},
		},
		// Watch diff_payment to update paid_change
		diff_payment(newVal) {
			if (this.is_user_editing_paid_change) {
				return;
			}

			const lastEditWasCash = this.last_payment_change_was_cash;

			if (newVal < 0) {
				const changeDue = -newVal;

				if (this.shouldAutoApplyCreditChange || lastEditWasCash === false) {
					this.paid_change = this.flt(changeDue, this.currency_precision);
					this.credit_change = 0;
				} else {
					this.paid_change = changeDue;
				}
			} else {
				this.updateCreditChange(0);
			}

			this.last_payment_change_was_cash = null;
		},
		// Watch paid_change to validate and update credit_change
		paid_change(newVal) {
			const changeLimit = Math.max(-this.diff_payment, 0);
			if (newVal > changeLimit) {
				this.paid_change = changeLimit;
				this.credit_change = 0;
				this.paid_change_rules = ["Paid change can not be greater than total change!"];
			} else {
				this.paid_change_rules = [];
				this.credit_change = this.flt(newVal - changeLimit, this.currency_precision);
			}

			const effectivePaid = Math.min(this.paid_change, changeLimit);
			const creditAmount = this.flt(changeLimit - effectivePaid, this.currency_precision);

			if (this.invoice_doc) {
				this.invoice_doc.paid_change = effectivePaid;
				this.invoice_doc.credit_change = creditAmount > 0 ? creditAmount : 0;
			}
		},
		// Watch loyalty_amount to handle loyalty points redemption
		loyalty_amount(value) {
			if (!this.invoice_doc) {
				return;
			}
			const amount = parseFloat(value) || 0;
			// Use epsilon to handle floating point comparison issues
			if (amount > this.available_points_amount + 0.001) {
				this.invoice_doc.loyalty_amount = 0;
				this.invoice_doc.redeem_loyalty_points = 0;
				this.invoice_doc.loyalty_points = 0;
				this.loyalty_amount = 0;
				this.eventBus.emit("show_message", {
					title: `Loyalty Amount can not be more than ${this.available_points_amount}`,
					color: "error",
				});
			} else {
				this.invoice_doc.loyalty_amount = this.flt(this.loyalty_amount);
				this.invoice_doc.redeem_loyalty_points = 1;

				// Calculate points to redeem, handling currency conversion if needed
				let baseAmount = amount;
				const docCurrency = this.invoice_doc.currency;
				const baseCurrency = this.pos_profile.currency;

				if (docCurrency && baseCurrency && docCurrency !== baseCurrency) {
					baseAmount = amount * (this.invoice_doc.conversion_rate || 1);
				}

				this.invoice_doc.loyalty_points = parseInt(
					baseAmount / (this.customer_info.conversion_factor || 1),
				);

				if (!this.is_credit_sale && this.invoice_doc.payments) {
					const default_payment = this.invoice_doc.payments.find((p) => p.default === 1);
					if (default_payment) {
						const invoice_total = this.invoice_doc.rounded_total || this.invoice_doc.grand_total;
						const other_payments = this.invoice_doc.payments.reduce((sum, p) => {
							if (p !== default_payment) {
								return sum + this.flt(p.amount);
							}
							return sum;
						}, 0);
						const loyalty = this.flt(this.invoice_doc.loyalty_amount);
						const credit = this.flt(this.redeemed_customer_credit);

						let new_amount = invoice_total - loyalty - credit - other_payments;
						if (new_amount < 0) new_amount = 0;

						default_payment.amount = this.flt(new_amount, this.currency_precision);
					}
				}
			}
		},
		// Watch redeemed_customer_credit to validate
		redeemed_customer_credit(newVal) {
			if (newVal > this.available_customer_credit) {
				this.redeemed_customer_credit = this.available_customer_credit;
				this.eventBus.emit("show_message", {
					title: `You can redeem customer credit up to ${this.available_customer_credit}`,
					color: "error",
				});
			}
		},
		// Recalculate total redeemed credit whenever credit entries change
		customer_credit_dict: {
			handler(newVal) {
				const total = newVal.reduce((sum, row) => sum + this.flt(row.credit_to_redeem || 0), 0);
				this.redeemed_customer_credit = this.flt(total, this.currency_precision);
			},
			deep: true,
		},
		// Watch sales_person to update sales_team
		sales_person(newVal) {
			if (!this.invoice_doc) {
				return;
			}
			if (newVal) {
				this.invoice_doc.sales_team = [
					{
						sales_person: newVal,
						allocated_percentage: 100,
					},
				];
				console.log("Updated sales_team with sales_person:", newVal);
			} else {
				this.invoice_doc.sales_team = [];
				console.log("Cleared sales_team");
			}
		},
		// Watch is_credit_sale to reset cash payments
		is_credit_sale(newVal) {
			if (!this.invoice_doc) {
				return;
			}
			if (newVal) {
				// If credit sale is enabled, set cash payment to 0
				this.invoice_doc.payments.forEach((payment) => {
					if (payment.mode_of_payment.toLowerCase() === "cash") {
						payment.amount = 0;
					}
				});
			} else {
				// If credit sale is disabled, set cash payment to invoice total
				this.invoice_doc.payments.forEach((payment) => {
					if (payment.mode_of_payment.toLowerCase() === "cash") {
						payment.amount = this.invoice_doc.rounded_total || this.invoice_doc.grand_total;
					}
				});
			}
		},
		// Watch is_credit_return to toggle cashback payments
		is_credit_return(newVal) {
			if (!this.invoice_doc) {
				return;
			}
			if (newVal) {
				this.is_cashback = false;
				// Clear any payment amounts
				this.invoice_doc.payments.forEach((payment) => {
					payment.amount = 0;
					if (payment.base_amount !== undefined) {
						payment.base_amount = 0;
					}
				});
			} else {
				this.is_cashback = true;
				// Ensure default negative payment for returns
				this.ensureReturnPaymentsAreNegative();
			}
		},
		"invoice_doc.customer"(customer, previous) {
			if (customer && customer !== previous) {
				this.get_addresses();
				this.set_print_format();
			} else if (!customer) {
				this.addresses = [];
				this.print_format = "";
			}
		},
		"invoice_doc.posa_delivery_date"(date) {
			if (!date) {
				if (this.invoice_doc) {
					this.invoice_doc.shipping_address_name = null;
				}
				this.addresses = [];
				return;
			}
			if (this.invoice_doc && this.invoice_doc.customer) {
				this.get_addresses();
			}
		},
		customerInfoFromStore(newInfo) {
			this.customer_info = newInfo || "";
			this.sungas_receipt_email = (newInfo && newInfo.email_id) || "";
		},
		selectedCustomer(newCustomer, oldCustomer) {
			if (newCustomer === oldCustomer) {
				return;
			}
			this.customer_credit_dict = [];
			this.redeem_customer_credit = false;
			this.is_cashback = true;
			this.is_credit_return = false;
		},
	},
	methods: {
		extractSubmissionErrorMessage(exc) {
			if (!exc) {
				return __("Unknown error");
			}
			if (exc?._server_messages) {
				try {
					const parsed = JSON.parse(exc._server_messages);
					if (Array.isArray(parsed) && parsed.length) {
						const first = parsed[0];
						// Check if message is a JSON string containing errors (stock validation)
						try {
							const msgObj = JSON.parse(first);
							if (msgObj.errors && Array.isArray(msgObj.errors)) {
								return this.formatStockErrors(msgObj.errors);
							}
						} catch {
							/* Not a JSON string */
						}

						if (typeof first === "string") {
							return frappe.utils.strip_html(first);
						}
					}
				} catch {
					/* ignore parse issues */
				}
			}
			if (exc?.message) {
				try {
					const parsed = JSON.parse(exc.message);
					if (parsed.errors && Array.isArray(parsed.errors)) {
						return this.formatStockErrors(parsed.errors);
					}
				} catch {
					/* Not a JSON string */
				}
				return exc.message;
			}
			return exc.toString ? exc.toString() : __("Unknown error");
		},
		formatStockErrors(errors) {
			const msg = errors
				.map((e) => `${e.item_code} (${e.warehouse}) - ${this.formatFloat(e.available_qty)}`)
				.join("\n");
			const blocking = !this.stock_settings.allow_negative_stock || this.blockSaleBeyondAvailableQty;

			return blocking
				? __("Insufficient stock:\n{0}", [msg])
				: __("Stock is lower than requested:\n{0}", [msg]);
		},
		// Go back to invoice view and reset customer readonly
		back_to_invoice() {
			this.eventBus.emit("show_payment", "false");
			this.eventBus.emit("set_customer_readonly", false);
			this.$nextTick(() => {
				this.eventBus.emit("focus_item_search");
			});
		},
		finishSubmissionNavigation(clearInvoice = false) {
			this.back_to_invoice();
			if (clearInvoice) {
				this.addresses = [];
				this.eventBus.emit("clear_invoice");
				this.eventBus.emit("reset_posting_date");
			}
		},
		// Highlight and focus the submit button when payment screen opens
		handleShowPayment(data) {
			if (data === "true") {
				// NOTE: _applyLpgCashOverageOnOpen no longer called here
				// because show_payment fires BEFORE send_invoice_doc_payment;
				// at this point this.invoice_doc is still stale. The
				// overage logic now runs inside the send_invoice_doc_payment
				// handler below, AFTER the new invoice_doc is assigned.
				this.paymentVisible = true;
				this.$nextTick(() => {
					setTimeout(() => {
						const btn = this.$refs.submitButton;
						const el = btn && btn.$el ? btn.$el : btn;
						if (el) {
							el.scrollIntoView({ behavior: "smooth", block: "center" });
							el.focus();
							this.highlightSubmit = true;
						}
					}, 100);
				});
			} else {
				this.paymentVisible = false;
				this.highlightSubmit = false;
			}
		},

		// Phase-5 Sungas: track cashier-typed cash overage by item_code so
		// we can reconstruct rounded_total even after the pre-PAY
		// load_invoice round-trip wipes the row-level posa_amount_due.
		_onLpgAmountDueChanged({ item_code, amount } = {}) {
			if (!item_code) return;
			this._lpgOverageByCode = this._lpgOverageByCode || new Map();
			const n = Number(amount) || 0;
			if (n <= 0) {
				this._lpgOverageByCode.delete(item_code);
			} else {
				this._lpgOverageByCode.set(item_code, n);
			}
		},
		_clearLpgOverageStash() {
			if (this._lpgOverageByCode) {
				this._lpgOverageByCode.clear();
			}
		},

		// Phase-5 Sungas helper: derive total LPG cash overage from the
		// shared Pinia stash (invoiceStore.lpgTypedCash). The stash is
		// populated by ItemsTable.handleAmountDueChange every time the
		// cashier types in the expanded-row Total Amount field, and
		// survives all backend save/reload round-trips. Set rounded_total
		// and rounding_adjustment so the PAY dialog and the default Cash
		// payment reflect the rounded amount the customer is actually paying.
		_applyLpgCashOverageOnOpen() {
			if (!this.invoice_doc || !Array.isArray(this.invoice_doc.items)) {
				return;
			}
			const storeStash = this.invoiceStore?.lpgTypedCash;
			const legacyStash = this._lpgOverageByCode || new Map();
			let totalOverage = 0;
			let usedSource = "none";
			for (const row of this.invoice_doc.items) {
				const qty = Number(row.qty) || 0;
				const rate = Number(row.rate) || 0;
				const goodsValue = qty * rate;
				if (rate <= 0) continue;
				// Source priority: Pinia store -> eventBus stash -> row field.
				let amountDue = 0;
				if (storeStash && typeof storeStash.get === "function") {
					amountDue = Number(storeStash.get(row.item_code)) || 0;
					if (amountDue) usedSource = "store";
				}
				if (!amountDue) {
					amountDue = Number(legacyStash.get(row.item_code)) || 0;
					if (amountDue) usedSource = "eventBus";
				}
				if (!amountDue) {
					amountDue = Number(row.posa_amount_due) || 0;
					if (amountDue) usedSource = "row.posa_amount_due";
				}
				if (amountDue > 0) {
					const diff = amountDue - goodsValue;
					if (diff > 0.01 && diff <= rate) {
						totalOverage += diff;
						// Restamp posa_amount_due on the row so the backend
						// apply_cash_overage hook books the overage to
						// Round Off Expense on submit. (The pre-PAY
						// load_invoice wiped this field; we restore it here.)
						row.posa_amount_due = amountDue;
					}
				}
			}
			totalOverage = Math.round(totalOverage * 100) / 100;

			const grandTotal = Number(this.invoice_doc.grand_total) || 0;
			if (totalOverage > 0.01) {
				this.invoice_doc.rounding_adjustment = totalOverage;
				this.invoice_doc.rounded_total =
					Math.round((grandTotal + totalOverage) * 100) / 100;
				if (this.invoice_doc.base_rounding_adjustment !== undefined) {
					this.invoice_doc.base_rounding_adjustment = totalOverage;
				}
				if (this.invoice_doc.base_rounded_total !== undefined) {
					this.invoice_doc.base_rounded_total = this.invoice_doc.rounded_total;
				}
				const payments = Array.isArray(this.invoice_doc.payments)
					? this.invoice_doc.payments
					: [];
				const defaultCash = payments.find(
					(p) =>
						p &&
						p.default === 1 &&
						String(p.mode_of_payment || "").toLowerCase().includes("cash"),
				);
				if (defaultCash) {
					defaultCash.amount = this.invoice_doc.rounded_total;
					if (defaultCash.base_amount !== undefined) {
						defaultCash.base_amount = this.invoice_doc.rounded_total;
					}
				}
				console.log("[LPG-Overage] applied", {
					grandTotal,
					totalOverage,
					roundedTotal: this.invoice_doc.rounded_total,
					source: usedSource,
				});
			} else {
				console.log("[LPG-Overage] no overage to apply", {
					grandTotal,
					stashSize: storeStash?.size || 0,
				});
			}
		},
		// Reset all cash payments to zero
		reset_cash_payments() {
			this.invoice_doc.payments.forEach((payment) => {
				if (payment.mode_of_payment.toLowerCase() === "cash") {
					payment.amount = 0;
				}
			});
		},
		// Ensure all payments are negative for return invoices
		ensureReturnPaymentsAreNegative() {
			if (!this.invoice_doc || !this.invoice_doc.is_return || !this.is_cashback) {
				return;
			}
			// Check if any payment amount is set
			let hasPaymentSet = false;
			this.invoice_doc.payments.forEach((payment) => {
				if (Math.abs(payment.amount) > 0) {
					hasPaymentSet = true;
				}
			});
			// If no payment set, set the default one
			if (!hasPaymentSet) {
				const default_payment = this.invoice_doc.payments.find((payment) => payment.default === 1);
				if (default_payment) {
					const amount = this.invoice_doc.rounded_total || this.invoice_doc.grand_total;
					default_payment.amount = -Math.abs(amount);
					if (default_payment.base_amount !== undefined) {
						default_payment.base_amount = -Math.abs(amount);
					}
				}
			}
			// Ensure all set payments are negative
			this.invoice_doc.payments.forEach((payment) => {
				if (payment.amount > 0) {
					payment.amount = -Math.abs(payment.amount);
				}
				if (payment.base_amount !== undefined && payment.base_amount > 0) {
					payment.base_amount = -Math.abs(payment.base_amount);
				}
			});
		},
		// Submit payment after validation
		async submit(event, payment_received = false, print = false) {
			this.loading = true;
			try {
				// For return invoices, ensure payment amounts are negative
				if (this.invoice_doc.is_return) {
					this.ensureReturnPaymentsAreNegative();
				}
				// Validate total payments only if not credit sale and invoice total is not zero
				if (
					!this.is_credit_sale &&
					!this.invoice_doc.is_return &&
					this.total_payments <= 0 &&
					(this.invoice_doc.rounded_total || this.invoice_doc.grand_total) > 0
				) {
					this.eventBus.emit("show_message", {
						title: `Please enter payment amount`,
						color: "error",
					});
					frappe.utils.play_sound("error");
					return;
				}
				// Sungas posa-0034: split payments are fine -- the old "cash alone must cover the total" check
				// blocked cash + POS + transfer. Cash part is rounded UP to the next N100 (no coins change).
				if (!this.invoice_doc.is_return) {
					this.sungasRoundCashPart();
				}
				// Validate partial payments only if not credit sale and invoice total is not zero
				if (
					!this.is_credit_sale &&
					!this.pos_profile.posa_allow_partial_payment &&
					this.total_payments < (this.invoice_doc.rounded_total || this.invoice_doc.grand_total) &&
					(this.invoice_doc.rounded_total || this.invoice_doc.grand_total) > 0
				) {
					this.eventBus.emit("show_message", {
						title: `The amount paid is not complete`,
						color: "error",
					});
					frappe.utils.play_sound("error");
					return;
				}
				// Validate phone payment
				let phone_payment_is_valid = true;
				if (!payment_received) {
					this.invoice_doc.payments.forEach((payment) => {
						if (
							payment.type === "Phone" &&
							![0, "0", "", null, undefined].includes(payment.amount)
						) {
							phone_payment_is_valid = false;
						}
					});
					if (!phone_payment_is_valid) {
						this.eventBus.emit("show_message", {
							title: __("Please request phone payment or use another payment method"),
							color: "error",
						});
						frappe.utils.play_sound("error");
						return;
					}
				}
				// Validate paid_change
				const changeLimit = Math.max(-this.diff_payment, 0);
				if (this.paid_change > changeLimit) {
					this.eventBus.emit("show_message", {
						title: `Paid change cannot be greater than total change!`,
						color: "error",
					});
					frappe.utils.play_sound("error");
					return;
				}
				// Validate cashback
				let total_change = this.flt(this.flt(this.paid_change) + this.flt(-this.credit_change));
				if (this.is_cashback && total_change !== changeLimit) {
					this.eventBus.emit("show_message", {
						title: `Error in change calculations!`,
						color: "error",
					});
					frappe.utils.play_sound("error");
					return;
				}
				// Validate customer credit redemption
				let credit_calc_check = this.customer_credit_dict.filter((row) => {
					return this.flt(row.credit_to_redeem) > this.flt(row.total_credit);
				});
				if (credit_calc_check.length > 0) {
					this.eventBus.emit("show_message", {
						title: `Redeemed credit cannot be greater than its total.`,
						color: "error",
					});
					frappe.utils.play_sound("error");
					return;
				}
				if (
					!this.invoice_doc.is_return &&
					this.redeemed_customer_credit >
						(this.invoice_doc.rounded_total || this.invoice_doc.grand_total)
				) {
					this.eventBus.emit("show_message", {
						title: `Cannot redeem customer credit more than invoice total`,
						color: "error",
					});
					frappe.utils.play_sound("error");
					return;
				}
				// Proceed to submit the invoice
				// We rely on backend validation in submit_invoice to catch stock issues
				await this.submit_invoice(print);
			} catch (error) {
				console.error("An error occurred during submission:", error);
				// Optionally, emit a generic error message to the user
				this.eventBus.emit("show_message", {
					title: __("An unexpected error occurred. Please check the console for details."),
					color: "error",
				});
			} finally {
				this.loading = false;
			}
		},

		// Submit invoice to backend after all validations
		async submit_invoice(print) {
			// For return invoices, ensure payments are negative one last time
			if (this.invoice_doc.is_return) {
				this.ensureReturnPaymentsAreNegative();
			}
			let totalPayedAmount = 0;
			this.invoice_doc.payments.forEach((payment) => {
				payment.amount = this.flt(payment.amount);
				totalPayedAmount += payment.amount;
			});
			if (this.invoice_doc.is_return && totalPayedAmount === 0) {
				this.invoice_doc.is_pos = 0;
			}
			if (this.customer_credit_dict.length) {
				this.customer_credit_dict.forEach((row) => {
					row.credit_to_redeem = this.flt(row.credit_to_redeem);
				});
			}
			const changeLimit = !this.invoice_doc.is_return ? Math.max(-this.diff_payment, 0) : 0;
			const paidChange = !this.invoice_doc.is_return
				? this.flt(Math.min(this.paid_change, changeLimit), this.currency_precision)
				: 0;
			const creditChange = !this.invoice_doc.is_return
				? this.flt(Math.max(changeLimit - paidChange, 0), this.currency_precision)
				: 0;

			if (this.invoice_doc) {
				this.invoice_doc.paid_change = paidChange;
				this.invoice_doc.credit_change = creditChange;
			}

			if (!this.invoice_doc.is_return) {
				this.credit_change = creditChange ? -creditChange : 0;
				this.paid_change = paidChange;
			}

			let data = {
				total_change: changeLimit,
				paid_change: paidChange,
				credit_change: creditChange,
				redeemed_customer_credit: this.redeemed_customer_credit,
				customer_credit_dict: this.customer_credit_dict,
				is_cashback: this.is_cashback,
			};

			if (isOffline()) {
				try {
					saveOfflineInvoice({ data: data, invoice: this.invoice_doc });
					this.eventBus.emit("pending_invoices_changed", getPendingOfflineInvoiceCount());
					this.eventBus.emit("show_message", {
						title: __("Invoice saved offline"),
						color: "warning",
					});
					if (print) {
						this.print_offline_invoice(this.invoice_doc);
					}
					this.eventBus.emit("clear_invoice");
					this.eventBus.emit("focus_item_search");
					this.eventBus.emit("reset_posting_date");
					this.back_to_invoice();
					return;
				} catch (error) {
					this.eventBus.emit("show_message", {
						title: __("Cannot Save Offline Invoice: ") + (error.message || __("Unknown error")),
						color: "error",
					});
					return;
				}
			}

			try {
				const r = await frappe.call({
					method:
						this.invoiceType === "Order" && this.pos_profile.posa_create_only_sales_order
							? "posawesome.posawesome.api.sales_orders.submit_sales_order"
							: this.invoiceType === "Quotation"
								? "posawesome.posawesome.api.quotations.submit_quotation"
								: "posawesome.posawesome.api.invoices.submit_invoice",
					args: {
						data: data,
						invoice: this.invoice_doc,
						order: this.invoice_doc,
						submit_in_background: this.pos_profile.posa_allow_submissions_in_background_job,
					},
				});

				if (!r.message) {
					if (
						this.pos_profile?.posa_allow_submissions_in_background_job &&
						this.eventBus &&
						typeof this.eventBus.emit === "function"
					) {
						this.eventBus.emit("invoice_submission_failed", {
							invoice: this.invoice_doc?.name,
							reason: __("No response from server"),
						});
					}
					this.eventBus.emit("show_message", {
						title: __("Error submitting invoice: No response from server"),
						color: "error",
					});
					return;
				}

				const docstatus = r.message?.docstatus;
				const status = r.message?.status;
				const responseInvoiceName = r.message?.name || this.invoice_doc?.name;
				const backgroundReason =
					r.message?.error || r.message?.exc || r.message?.exception || r.message?.message;

				const wasSubmitted =
					docstatus === 1 || status === 1 || (docstatus === undefined && status === undefined);

				if (!wasSubmitted && backgroundReason) {
					if (this.pos_profile?.posa_allow_submissions_in_background_job) {
						if (this.eventBus && typeof this.eventBus.emit === "function") {
							this.eventBus.emit("invoice_submission_failed", {
								invoice: responseInvoiceName,
								reason: backgroundReason,
							});
						}
					}

					this.eventBus.emit("show_message", {
						title: __("Error submitting invoice: {0}", [responseInvoiceName || ""]),
						color: "error",
						detail: backgroundReason,
					});
					this.finishSubmissionNavigation(true);
					this.scheduleBackgroundStatusCheck(responseInvoiceName, r.message?.doctype);
					return;
				}

				if (print) {
					this.load_print_page();
				}
				// Sungas posa-0032: optional email copy (saved on the customer when they had none).
				if (this.sungas_receipt_email && !this.invoice_doc.is_return) {
					const inv = this.invoice_doc.name;
					const email = this.sungas_receipt_email;
					frappe.call({ method: "sungas.pos_sale_rules.email_receipt", args: { invoice: inv, email } })
						.then(() => this.eventBus.emit("show_message", { title: __("Receipt emailed to {0}", [email]), color: "success" }))
						.catch(() => this.eventBus.emit("show_message", { title: __("Receipt could not be emailed to {0}", [email]), color: "warning" }));
				}
				this.customer_credit_dict = [];
				this.redeem_customer_credit = false;
				this.is_cashback = true;
				this.is_credit_return = false;
				this.sales_person = "";
				this.eventBus.emit("set_last_invoice", this.invoice_doc.name);
				this.eventBus.emit("show_message", {
					title:
						this.invoiceType === "Order" && this.pos_profile.posa_create_only_sales_order
							? __("Sales Order {0} is Submitted", [r.message.name])
							: this.invoiceType === "Quotation"
								? __("Quotation {0} is Submitted", [r.message.name])
								: __("Invoice {0} is Submitted", [r.message.name]),
					color: "success",
				});
				frappe.utils.play_sound("submit");
				const submittedItems = Array.isArray(this.invoice_doc.items) ? this.invoice_doc.items : [];
				updateLocalStock(submittedItems);
				stockCoordinator.applyInvoiceConsumption(submittedItems, {
					source: "invoice",
				});
				const submittedCodes = submittedItems
					.map((item) => (item ? item.item_code : null))
					.filter((code) => code !== undefined && code !== null);
				this.eventBus.emit("invoice_stock_adjusted", {
					items: submittedItems,
					item_codes: submittedCodes,
					timestamp: Date.now(),
				});
				this.finishSubmissionNavigation(true);
				this.scheduleBackgroundStatusCheck(responseInvoiceName, r.message?.doctype);
			} catch (exc) {
				console.error("Error submitting invoice:", exc);
				let errorMsg = this.extractSubmissionErrorMessage(exc);
				if (errorMsg.includes("Amount must be negative")) {
					this.eventBus.emit("show_message", {
						title: __("Fixing payment amounts for return invoice..."),
						color: "warning",
					});
					this.invoice_doc.payments.forEach((payment) => {
						if (payment.amount > 0) {
							payment.amount = -Math.abs(payment.amount);
						}
						if (payment.base_amount > 0) {
							payment.base_amount = -Math.abs(payment.base_amount);
						}
					});
					console.log("Retrying submission with fixed payment amounts");
					setTimeout(() => {
						this.submit_invoice(print);
					}, 500);
				} else {
					if (
						this.pos_profile?.posa_allow_submissions_in_background_job &&
						this.eventBus &&
						typeof this.eventBus.emit === "function"
					) {
						this.eventBus.emit("invoice_submission_failed", {
							invoice: this.invoice_doc?.name,
							reason: errorMsg,
						});
					}
					this.eventBus.emit("show_message", {
						title: __("Error submitting invoice: ") + errorMsg,
						color: "error",
					});
					if (this.pos_profile?.posa_allow_submissions_in_background_job) {
						this.finishSubmissionNavigation(true);
						this.scheduleBackgroundStatusCheck(this.invoice_doc?.name, this.invoice_doc?.doctype);
					}
				}
			}
		},
		scheduleBackgroundStatusCheck(invoiceName, doctype) {
			this.clearBackgroundStatusCheck();
			if (!this.pos_profile?.posa_allow_submissions_in_background_job) {
				return;
			}
			if (!invoiceName) {
				return;
			}
			this.backgroundStatusCheck = setTimeout(async () => {
				try {
					const result = await frappe.call({
						method: "frappe.client.get_value",
						args: {
							doctype: doctype || this.invoice_doc?.doctype || "Sales Invoice",
							filters: { name: invoiceName },
							fieldname: ["docstatus"],
						},
					});
					const status = result?.message?.docstatus;
					if (status === 1) {
						return;
					}
					const reason = this.__("Invoice is still in draft after background submission.");
					if (this.eventBus && typeof this.eventBus.emit === "function") {
						this.eventBus.emit("invoice_submission_failed", {
							invoice: invoiceName,
							reason,
						});
					}
					this.eventBus.emit("show_message", {
						title: __("Error submitting invoice: {0}", [invoiceName]),
						color: "error",
						detail: reason,
					});
				} catch (err) {
					console.error("Background status check failed", err);
				} finally {
					this.clearBackgroundStatusCheck();
				}
			}, 10000);
		},
		clearBackgroundStatusCheck() {
			if (this.backgroundStatusCheck) {
				clearTimeout(this.backgroundStatusCheck);
				this.backgroundStatusCheck = null;
			}
		},
		// Set full amount for a payment method (or negative for returns)
	set_full_amount(idx) {
    	const isReturn = this.invoice_doc.is_return || this.invoiceType === "Return";
    
   		// Get the clicked payment method's name from the button text
    	const clickedButton = event?.target?.textContent?.trim();
    	console.log("Clicked button text:", clickedButton);
    
    	// Determine total amount based on payment type
    	// Sungas posa-0031: Cash rounds UP to the next N100
    	let totalAmount;
		const clickedMode = this.invoice_doc.payments.find((p) => p.mode_of_payment === clickedButton);
		// Sungas posa-0035: by name -- every row arrives typed "Cash" (POS / Transfer too).
		const isCashPayment = this.isCashLikePayment(clickedMode || { mode_of_payment: clickedButton });
		if (isCashPayment && !isReturn) {
			// Sungas posa-0031: no change for cash -> round UP to the next N100 (kept as rounding income).
			const grandTotal = this.invoice_doc.grand_total || 0;
			totalAmount = this.sungasRoundCash(grandTotal);
       		 // Update rounded_total for display
        	this.invoice_doc.rounded_total = totalAmount;
        	this.invoice_doc.rounding_adjustment = totalAmount - grandTotal;
    	} else {
        	// Use exact grand_total for non-cash payments
        	totalAmount = this.invoice_doc.grand_total;
        	// Reset rounding for non-cash
        	this.invoice_doc.rounded_total = this.invoice_doc.grand_total;
        	this.invoice_doc.rounding_adjustment = 0;
    	}
		
    	console.log("Setting full amount for payment method idx:", idx);
    	console.log("Is Cash payment:", isCashPayment, "Total Amount:", totalAmount);
    	console.log("Current payments:", JSON.stringify(this.invoice_doc.payments));

   		// Reset all payment amounts first
    	this.invoice_doc.payments.forEach((payment) => {
        	payment.amount = 0;
        	if (payment.base_amount !== undefined) {
            	payment.base_amount = 0;
        	}
    	});

    	// Set amount only for clicked payment method
    	const clickedPayment = this.invoice_doc.payments.find(
        	(payment) => payment.mode_of_payment === clickedButton,
    	);

			if (clickedPayment) {
				console.log("Found clicked payment:", clickedPayment.mode_of_payment);
				let amount = isReturn ? -Math.abs(totalAmount) : totalAmount;
				clickedPayment.amount = amount;
				if (clickedPayment.base_amount !== undefined) {
					clickedPayment.base_amount = isReturn ? -Math.abs(amount) : amount;
				}
				console.log("Set amount for payment:", clickedPayment.mode_of_payment, "amount:", amount);
			} else {
				console.log("No payment found for button text:", clickedButton);
			}

			// Force Vue to update the view
			this.$forceUpdate();
		},
		// Set remaining amount for a payment method when focused
		set_rest_amount(idx) {
			const isReturn = this.invoice_doc.is_return || this.invoiceType === "Return";
			this.invoice_doc.payments.forEach((payment) => {
				if (payment.idx === idx && payment.amount === 0 && this.diff_payment > 0) {
					let amount = this.diff_payment;
					// Sungas posa-0031: only the cash part rounds UP to the next N100.
					if (this.isCashLikePayment(payment) && !isReturn) {
						amount = this.sungasRoundCash(amount);
						const extra = Math.round((amount - this.diff_payment) * 100) / 100;
						if (extra > 0) {
							this.invoice_doc.rounding_adjustment = Math.round(((this.invoice_doc.rounding_adjustment || 0) + extra) * 100) / 100;
							this.invoice_doc.rounded_total = Math.round(((this.invoice_doc.rounded_total || this.invoice_doc.grand_total) + extra) * 100) / 100;
						}
					}
					if (isReturn) {
						amount = -Math.abs(amount);
					}
					payment.amount = amount;
					if (payment.base_amount !== undefined) {
						payment.base_amount = isReturn ? -Math.abs(amount) : amount;
					}
				}
			});
		},
		sungasRoundCashPart() {
			const pays = this.invoice_doc.payments || [];
			const cash = pays.filter((p) => this.isCashLikePayment(p) && this.flt(p.amount) > 0);
			if (!cash.length && this.flt(this.invoice_doc.rounding_adjustment) >= 1) {
				// no cash any more -> drop the cash rounding (bank / card are exact)
				const g = this.flt(this.invoice_doc.grand_total);
				this.invoice_doc.rounded_total = Math.round(g);
				this.invoice_doc.rounding_adjustment = Math.round((Math.round(g) - g) * 100) / 100;
			}
			if (cash.length !== 1) return;
			const nonCash = pays.filter((p) => !cash.includes(p)).reduce((t, p) => t + this.flt(p.amount), 0);
			const grand = this.flt(this.invoice_doc.grand_total);
			const needed = Math.round(Math.max(0, grand - nonCash) * 100) / 100;
			if (needed <= 0) return;
			const required = this.sungasRoundCash(needed);
			const p = cash[0];
			if (this.flt(p.amount) < required && this.flt(p.amount) > needed - 100) {
				p.amount = required;
				if (p.base_amount !== undefined) {
					p.base_amount = this.flt(required * (this.invoice_doc.conversion_rate || 1), this.currency_precision);
				}
				this.eventBus.emit("show_message", {
					title: __("Cash rounded up to {0} (next N100, no change)", [this.formatCurrency(required)]),
					color: "info",
				});
			}
			if (this.flt(p.amount) >= required) {
				const adj = Math.round((required - needed) * 100) / 100;
				this.invoice_doc.rounding_adjustment = adj;
				this.invoice_doc.rounded_total = Math.round((grand + adj) * 100) / 100;
			}
		},
		sungasRoundCash(value) {
			const v = Math.round(Number(value || 0) * 100) / 100;
			return v <= 0 ? v : Math.ceil(v / 100) * 100;
		},
		// Clear all payment amounts
		clear_all_amounts() {
			this.invoice_doc.payments.forEach((payment) => {
				payment.amount = 0;
			});
		},
		// Open print page for invoice
		load_print_page() {
			const print_format =
				this.print_format ||
				this.pos_profile.print_format_for_online ||
				this.pos_profile.print_format;
			const letter_head = this.pos_profile.letter_head || 0;
			let doctype;
			const debugPrint = isDebugPrintEnabled();

			if (this.invoiceType === "Quotation") {
				doctype = "Quotation";
			} else if (this.invoiceType === "Order" && this.pos_profile.posa_create_only_sales_order) {
				doctype = "Sales Order";
			} else if (this.pos_profile.create_pos_invoice_instead_of_sales_invoice) {
				doctype = "POS Invoice";
			} else {
				doctype = "Sales Invoice";
			}
			let url =
				frappe.urllib.get_base_url() +
				"/printview?doctype=" +
				encodeURIComponent(doctype) +
				"&name=" +
				this.invoice_doc.name +
				"&trigger_print=1" +
				"&format=" +
				print_format +
				"&no_letterhead=" +
				letter_head;
			url = appendDebugPrintParam(url, debugPrint);
			const printOptions = {
				invoiceDoc: this.invoice_doc,
				allowOfflineFallback: isOffline(),
				triggerPrint: "1",
				debugPrint,
				debugInfo: {
					printFormat: print_format,
					templatePath: "online-printview",
				},
			};

			if (this.pos_profile.posa_open_print_in_new_tab) {
				if (isOffline()) {
					this.open_offline_invoice_preview(this.invoice_doc, {
						debugPrint,
						printFormat: print_format,
					});
					return;
				}
				let newTabUrl =
					frappe.urllib.get_base_url() +
					"/printview?doctype=" +
					encodeURIComponent(doctype) +
					"&name=" +
					this.invoice_doc.name +
					"&trigger_print=0" +
					"&format=" +
					print_format;

				if (this.pos_profile.letter_head) {
					newTabUrl += "&letterhead=" + encodeURIComponent(this.pos_profile.letter_head);
					newTabUrl += "&no_letterhead=0";
				} else {
					newTabUrl += "&no_letterhead=0";
				}

				newTabUrl = appendDebugPrintParam(newTabUrl, debugPrint);
				// Android Share → Print is more reliable, so keep trigger_print=0 and skip auto-print.
				const printWindow = window.open(newTabUrl, "_blank");
				watchPrintWindow(printWindow, {
					...printOptions,
					triggerPrint: "0",
					shouldPrint: false,
				});
				return;
			}

			if (this.pos_profile.posa_silent_print) {
				silentPrint(url, printOptions);
			} else {
				const printWindow = window.open(url, "Print");
				watchPrintWindow(printWindow, printOptions);
			}
		},
		// Print invoice using a more detailed offline template
		async print_offline_invoice(invoice) {
			if (!invoice) return;
			const html = await renderOfflineInvoiceHTML(invoice);
			const win = window.open("", "_blank");
			win.document.write(html);
			win.document.close();
			win.focus();
			win.print();
		},
		// Open offline invoice preview without triggering auto-print (for new-tab mode)
		async open_offline_invoice_preview(invoice, { debugPrint = false, printFormat = "" } = {}) {
			if (!invoice) return;
			const html = await renderOfflineInvoiceHTML(invoice);
			const win = window.open("", "_blank");
			if (!win) return;
			win.document.write(html);
			win.document.close();
			win.focus();
			if (debugPrint) {
				console.log("[POSAwesome][Print Debug]", {
					location: win.location?.href || null,
					online: navigator.onLine,
					trigger_print: "0",
					print_format: printFormat || null,
					template_path: "offline-fallback",
					should_print: false,
				});
			}
		},
		// Validate due date (should not be in the past)
		validate_due_date() {
			const today = frappe.datetime.now_date();
			const new_date = Date.parse(this.invoice_doc.due_date);
			const parse_today = Date.parse(today);
			if (new_date < parse_today) {
				this.invoice_doc.due_date = today;
			}
		},
		// Keyboard shortcuts for payment submit (Alt+X) and submit+print (Alt+P)
		handlePaymentShortcut(event) {
			if (!this.paymentVisible) {
				return;
			}

			const isAltOnly = event.altKey && !event.ctrlKey && !event.metaKey;
			const key = event.key.toLowerCase();

			if (isAltOnly && key === "p") {
				event.preventDefault();
				event.stopPropagation();
				this.submit(null, false, true);
				return;
			}

			if ((isAltOnly || event.ctrlKey || event.metaKey) && key === "x") {
				event.preventDefault();
				event.stopPropagation();
				this.submit(null, false, false);
			}
		},
		handleSubmitPaymentShortcut({ print = false } = {}) {
			if (!this.paymentVisible) {
				return;
			}

			this.$nextTick(() => {
				this.submit(null, false, print);
			});
		},
		// Get available customer credit and auto-allocate
		get_available_credit(use_credit) {
			this.clear_all_amounts();
			if (use_credit) {
				frappe
					.call("posawesome.posawesome.api.payments.get_available_credit", {
						customer: this.invoice_doc.customer,
						company: this.pos_profile.company,
					})
					.then((r) => {
						const data = r.message;
						if (data.length) {
							const amount = this.invoice_doc.rounded_total || this.invoice_doc.grand_total;
							let remainAmount = amount;
							data.forEach((row) => {
								if (remainAmount > 0) {
									if (remainAmount >= row.total_credit) {
										row.credit_to_redeem = row.total_credit;
										remainAmount -= row.total_credit;
									} else {
										row.credit_to_redeem = remainAmount;
										remainAmount = 0;
									}
								} else {
									row.credit_to_redeem = 0;
								}
							});
							this.customer_credit_dict = data;
						} else {
							this.customer_credit_dict = [];
						}
					});
			} else {
				this.customer_credit_dict = [];
			}
		},
		// Get customer addresses for shipping
		get_addresses() {
			const vm = this;
			if (!vm.invoice_doc || !vm.invoice_doc.customer) {
				vm.addresses = [];
				return;
			}
			frappe.call({
				method: "posawesome.posawesome.api.customers.get_customer_addresses",
				args: { customer: vm.invoice_doc.customer },
				async: true,
				callback: function (r) {
					if (!r.exc) {
						const records = Array.isArray(r.message) ? r.message : [];
						const normalized = records.map((row) => vm.normalizeAddress(row)).filter(Boolean);
						vm.addresses = normalized;
						if (
							vm.invoice_doc &&
							vm.invoice_doc.shipping_address_name &&
							!normalized.some((row) => row.name === vm.invoice_doc.shipping_address_name)
						) {
							vm.invoice_doc.shipping_address_name = null;
						}
					} else {
						vm.addresses = [];
					}
				},
			});
		},
		// Filter addresses for autocomplete
		addressFilter(item, queryText) {
			const record = (item && item.raw) || item || {};
			const searchText = (queryText || "").toLowerCase();
			if (!searchText) {
				return true;
			}
			const fields = [
				"address_title",
				"address_line1",
				"address_line2",
				"city",
				"state",
				"country",
				"name",
			];
			return fields.some((field) => {
				const value = record[field];
				if (!value) {
					return false;
				}
				return String(value).toLowerCase().includes(searchText);
			});
		},
		// Open dialog to add new address
		new_address() {
			if (!this.invoice_doc || !this.invoice_doc.customer) {
				this.eventBus.emit("show_message", {
					title: __("Please select a customer first"),
					color: "error",
				});
				return;
			}
			this.eventBus.emit("open_new_address", this.invoice_doc.customer);
		},
		// Get sales person names from API/localStorage
		get_sales_person_names() {
			const vm = this;
			if (vm.pos_profile.posa_local_storage && getSalesPersonsStorage().length) {
				try {
					vm.sales_persons = getSalesPersonsStorage();
				} catch (e) {
					console.error(e);
				}
			}
			frappe.call({
				method: "posawesome.posawesome.api.utilities.get_sales_person_names",
				callback: function (r) {
					if (r.message && r.message.length > 0) {
						vm.sales_persons = r.message.map((sp) => ({
							value: sp.name,
							title: sp.sales_person_name,
							sales_person_name: sp.sales_person_name,
							name: sp.name,
						}));
						if (vm.pos_profile.posa_local_storage) {
							setSalesPersonsStorage(vm.sales_persons);
						}
					} else {
						vm.sales_persons = [];
					}
				},
			});
		},
		// Request payment for phone type
		async request_payment() {
			this.phone_dialog = false;
			if (!this.invoice_doc.contact_mobile) {
				this.eventBus.emit("show_message", {
					title: __("Please set the customer's mobile number"),
					color: "error",
				});
				this.eventBus.emit("open_edit_customer");
				this.back_to_invoice();
				return;
			}

			this.eventBus.emit("freeze", { title: __("Waiting for payment...") });

			try {
				this.invoice_doc.payments.forEach((payment) => {
					payment.amount = this.flt(payment.amount);
				});

				const formData = {
					...this.invoice_doc,
					total_change: !this.invoice_doc.is_return ? Math.max(-this.diff_payment, 0) : 0,
					paid_change: !this.invoice_doc.is_return ? this.paid_change : 0,
					credit_change: -this.credit_change,
					redeemed_customer_credit: this.redeemed_customer_credit,
					customer_credit_dict: this.customer_credit_dict,
					is_cashback: this.is_cashback,
				};

				const updateResponse = await frappe.call({
					method: "posawesome.posawesome.api.invoices.update_invoice",
					args: { data: formData },
				});

				if (updateResponse?.message) {
					this.invoice_doc = updateResponse.message;
				}

				const paymentResponse = await frappe.call({
					method: "posawesome.posawesome.api.payments.create_payment_request",
					args: { doc: this.invoice_doc },
				});

				const payment_request_name = paymentResponse?.message?.name;
				if (!payment_request_name) {
					throw new Error("Payment request failed");
				}

				await new Promise((resolve, reject) => {
					setTimeout(async () => {
						try {
							const { message } = await frappe.db.get_value(
								"Payment Request",
								payment_request_name,
								["status", "grand_total"],
							);

							if (!message) {
								this.eventBus.emit("show_message", {
									title: __(
										"Payment request status could not be retrieved. Please try again",
									),
									color: "error",
								});
								resolve();
								return;
							}

							if (message.status !== "Paid") {
								this.eventBus.emit("show_message", {
									title: __(
										"Payment Request took too long to respond. Please try requesting for payment again",
									),
									color: "error",
								});
								resolve();
								return;
							}

							this.eventBus.emit("show_message", {
								title: __("Payment of {0} received successfully.", [
									this.formatCurrency(message.grand_total, this.invoice_doc.currency, 0),
								]),
								color: "success",
							});

							const doc = await frappe.db.get_doc(
								this.invoice_doc.doctype,
								this.invoice_doc.name,
							);
							this.invoice_doc = doc;
							this.submit(null, true);
							resolve();
						} catch (error) {
							reject(error);
						}
					}, 30000);
				});
			} catch (error) {
				console.error("Payment request error:", error);
				this.eventBus.emit("show_message", {
					title: __(error.message || "Payment request failed"),
					color: "error",
				});
			} finally {
				this.eventBus.emit("unfreeze");
			}
		},
		// Get M-Pesa payment modes from backend
		get_mpesa_modes() {
			const vm = this;
			frappe.call({
				method: "posawesome.posawesome.api.m_pesa.get_mpesa_mode_of_payment",
				args: { company: vm.pos_profile.company },
				async: true,
				callback: function (r) {
					if (!r.exc) {
						vm.mpesa_modes = r.message;
					} else {
						vm.mpesa_modes = [];
					}
				},
			});
		},
		// Check if payment is M-Pesa C2B
		is_mpesa_c2b_payment(payment) {
			if (this.mpesa_modes.includes(payment.mode_of_payment) && payment.type === "Bank") {
				payment.amount = 0;
				return true;
			} else {
				return false;
			}
		},
		// Open M-Pesa payment dialog
		mpesa_c2b_dialog(payment) {
			const data = {
				company: this.pos_profile.company,
				mode_of_payment: payment.mode_of_payment,
				customer: this.invoice_doc.customer,
			};
			this.eventBus.emit("open_mpesa_payments", data);
		},
		// Set M-Pesa payment as customer credit
		set_mpesa_payment(payment) {
			this.pos_profile.use_customer_credit = true;
			this.redeem_customer_credit = true;
			const invoiceAmount = this.invoice_doc.rounded_total || this.invoice_doc.grand_total;
			let amount =
				payment.unallocated_amount > invoiceAmount ? invoiceAmount : payment.unallocated_amount;
			amount = amount > 0 ? amount : 0;
			const advance = {
				type: "Advance",
				credit_origin: payment.name,
				total_credit: this.flt(payment.unallocated_amount),
				credit_to_redeem: this.flt(amount),
			};
			this.clear_all_amounts();
			this.customer_credit_dict.push(advance);
		},
		// Normalize address records returned from the server
		normalizeAddress(address) {
			if (!address) {
				return null;
			}
			const normalized = { ...address };
			const fallback = normalized.address_title || normalized.address_line1 || normalized.name || "";
			normalized.address_title = normalized.address_title || fallback;
			normalized.display_title = fallback;
			return normalized;
		},
		// Update delivery date after selection
		update_delivery_date() {
			const formatted = this.formatDate(this.new_delivery_date);
			if (this.invoice_doc) {
				this.invoice_doc.posa_delivery_date = formatted;
				if (!formatted) {
					this.invoice_doc.shipping_address_name = null;
				}
			} else {
				this.invoiceStore.mergeInvoiceDoc({ posa_delivery_date: formatted });
			}
			if (!formatted) {
				this.addresses = [];
			}
		},
		// Update purchase order date after selection
		update_po_date() {
			this.invoice_doc.po_date = this.formatDate(this.new_po_date);
		},
		// Update credit due date after selection
		update_credit_due_date() {
			this.invoice_doc.due_date = this.formatDate(this.new_credit_due_date);
		},
		// Apply preset or typed number of days to set due date
		applyDuePreset(days) {
			if (days === null || days === "") {
				return;
			}
			const westernDays = formatUtils.fromArabicNumerals(String(days));
			if (isNaN(westernDays)) {
				return;
			}
			const parsed = parseInt(westernDays, 10);
			const d = new Date();
			d.setDate(d.getDate() + parsed);
			this.new_credit_due_date = this.formatDateDisplay(d);
			this.credit_due_days = parsed;
			this.update_credit_due_date();
		},
		// Apply days entered in dialog
		applyCustomDays() {
			this.applyDuePreset(this.custom_days_value);
			this.custom_days_dialog = false;
		},
		calculateReturnValidUntil(baseDate) {
			const formattedBase = this.formatDate(baseDate);
			if (!formattedBase) {
				return null;
			}
			const parsed = new Date(formattedBase);
			if (Number.isNaN(parsed.getTime())) {
				return null;
			}
			const profileDays = parseInt(this.pos_profile?.posa_return_validity_days ?? 0, 10);
			const settingsDays = parseInt(this.pos_settings?.posa_return_validity_days ?? 0, 10);
			const daysSetting = Number.isFinite(profileDays) && profileDays > 0 ? profileDays : settingsDays;
			if (Number.isFinite(daysSetting) && daysSetting > 0) {
				parsed.setDate(parsed.getDate() + daysSetting);
			}
			const year = parsed.getFullYear();
			const month = `0${parsed.getMonth() + 1}`.slice(-2);
			const day = `0${parsed.getDate()}`.slice(-2);
			return `${year}-${month}-${day}`;
		},
		initializeReturnValidity(invoice_doc) {
			if (!this.returnValidityEnabled || !invoice_doc || invoice_doc.is_return) {
				this.return_valid_upto_date = null;
				if (invoice_doc) {
					invoice_doc.posa_return_valid_upto = null;
				}
				return;
			}

			const existing = invoice_doc.posa_return_valid_upto;
			const proposedDate =
				existing ||
				this.calculateReturnValidUntil(invoice_doc.posting_date || frappe.datetime.nowdate());

			if (proposedDate) {
				const backendDate = this.formatDate(proposedDate);
				invoice_doc.posa_return_valid_upto = backendDate;
				this.return_valid_upto_date = this.formatDateDisplay(backendDate);
			}
		},
		updateReturnValidUpto(value) {
			if (!this.returnValidityEnabled) {
				return;
			}
			const formatted = this.formatDate(value);
			this.return_valid_upto_date = this.formatDateDisplay(formatted);
			if (this.invoice_doc) {
				this.invoice_doc.posa_return_valid_upto = formatted;
			} else {
				this.invoiceStore.mergeInvoiceDoc({ posa_return_valid_upto: formatted });
			}
		},
		// Format date to YYYY-MM-DD
		formatDate(date) {
			if (!date) return null;
			if (typeof date === "string") {
				const western = formatUtils.fromArabicNumerals(date);
				if (/^\d{4}-\d{2}-\d{2}$/.test(western)) {
					return western;
				}
				if (/^\d{1,2}-\d{1,2}-\d{4}$/.test(western)) {
					const [d, m, y] = western.split("-");
					return `${y}-${m.padStart(2, "0")}-${d.padStart(2, "0")}`;
				}
				date = western;
			}
			const d = new Date(formatUtils.fromArabicNumerals(String(date)));
			if (!isNaN(d.getTime())) {
				const year = d.getFullYear();
				const month = `0${d.getMonth() + 1}`.slice(-2);
				const day = `0${d.getDate()}`.slice(-2);
				return `${year}-${month}-${day}`;
			}
			return formatUtils.fromArabicNumerals(String(date));
		},

		formatDateDisplay(date) {
			if (!date) return "";
			const western = formatUtils.fromArabicNumerals(String(date));
			if (typeof date === "string" && /^\d{4}-\d{2}-\d{2}$/.test(western)) {
				const [y, m, d] = western.split("-");
				return formatUtils.toArabicNumerals(`${d}-${m}-${y}`);
			}
			const d = new Date(western);
			if (!isNaN(d.getTime())) {
				const year = d.getFullYear();
				const month = `0${d.getMonth() + 1}`.slice(-2);
				const day = `0${d.getDate()}`.slice(-2);
				return formatUtils.toArabicNumerals(`${day}-${month}-${year}`);
			}
			return formatUtils.toArabicNumerals(western);
		},
		// Show paid amount info message
		showPaidAmount() {
			this.eventBus.emit("show_message", {
				title: `Total Paid Amount: ${this.formatCurrency(this.total_payments)}`,
				color: "info",
			});
		},
		// Format customer credit source label for display
		creditSourceLabel(row) {
			if (!row) {
				return "";
			}
			const sourceLabel = row.source_type ? this.__(row.source_type) : null;
			if (sourceLabel) {
				return `${sourceLabel}: ${row.credit_origin}`;
			}
			return row.credit_origin;
		},
		// Show diff payment info message
		showDiffPayment() {
			if (!this.invoice_doc) return;
			this.eventBus.emit("show_message", {
				title: `To Be Paid: ${this.formatCurrency(
					this.diff_payment < 0 ? -this.diff_payment : this.diff_payment,
				)}`,
				color: "info",
			});
		},
		// Show paid change info message
		showPaidChange() {
			this.eventBus.emit("show_message", {
				title: `Paid Change: ${this.formatCurrency(this.paid_change)}`,
				color: "info",
			});
		},
		// Show credit change info message
		showCreditChange(value) {
			const sanitizedValue = this.flt(value || 0, this.currency_precision);
			if (sanitizedValue > 0) {
				this.updateCreditChange(sanitizedValue);
			} else {
				this.updateCreditChange(0);
			}
		},
		handlePaymentAmountChange(payment, event) {
			this.last_payment_change_was_cash = this.isCashLikePayment(payment);
			format.methods.setFormatedCurrency.call(this, payment, "amount", null, false, event);

			this.$nextTick(() => {
				this.autoBalancePayments(payment);
			});
		},
		setPaymentToDenomination(payment, amount) {
			payment.amount = amount;
			if (payment.base_amount !== undefined) {
				const conversion_rate = this.invoice_doc.conversion_rate || 1;
				payment.base_amount = this.flt(amount * conversion_rate, this.currency_precision);
			}
			this.last_payment_change_was_cash = this.isCashLikePayment(payment);
			this.$nextTick(() => {
				this.autoBalancePayments(payment);
			});
		},
		autoBalancePayments(excludePayment) {
			// Sungas posa-0036: show the cash rounding on screen as soon as amounts change.
			const isRet = this.invoice_doc.is_return || this.invoiceType === "Return";
			if (!isRet) this.sungasRoundCashPart();
			// Auto-subtract from other payments if we have an excess
			const invoice_total = this.invoice_doc.rounded_total || this.invoice_doc.grand_total;

			// Calculate current total paid
			const current_total_paid = this.paymentAmountSummary.total;

			const excess = this.flt(current_total_paid - invoice_total, this.currency_precision);

			if (excess > 0) {
				// Find other payments with amount > 0 to reduce
				// We filter out the current payment being edited to avoid circular issues
				// Sungas posa-0036: never change POS / Transfer amounts (they must match the terminal / bank);
				// extra cash is change. Only cash rows are reduced, and only when a non-cash amount was edited.
				const otherPayments = this.invoice_doc.payments.filter(
					(p) => p !== excludePayment && this.flt(p.amount) > 0 &&
						(isRet || (this.isCashLikePayment(p) && !this.isCashLikePayment(excludePayment))),
				);

				// Sort by amount descending to reduce larger chunks first
				otherPayments.sort((a, b) => this.flt(b.amount) - this.flt(a.amount));

				let remaining_excess = excess;

				for (const other of otherPayments) {
					if (remaining_excess <= 0) break;

					const otherAmount = this.flt(other.amount, this.currency_precision);
					const reduction = Math.min(otherAmount, remaining_excess);
					const newAmount = this.flt(otherAmount - reduction, this.currency_precision);

					other.amount = newAmount;
					if (other.base_amount !== undefined) {
						// Approximate base amount update, though submit logic recalculates it
						other.base_amount = this.flt(
							newAmount / (this.exchange_rate || 1),
							this.currency_precision,
						);
					}

					remaining_excess = this.flt(remaining_excess - reduction, this.currency_precision);
				}
				if (!isRet) this.sungasRoundCashPart();
			}
		},
		getVisibleDenominations(payment) {
			if (!this.invoice_doc || !payment) return [];
			const currency = this.invoice_doc.currency;

			const current_total_paid = this.total_payments;
			const { amountByPayment } = this.paymentAmountSummary;
			const current_payment_amount = amountByPayment.get(payment) || 0;

			const other_payments = current_total_paid - current_payment_amount;

			const invoice_total = this.flt(
				this.invoice_doc.rounded_total || this.invoice_doc.grand_total,
				this.currency_precision,
			);

			const amount_to_pay = invoice_total - other_payments;

			if (amount_to_pay <= 0) return [];

			// Sungas posa-0034: cash suggestions start at the next N100 (cash part never needs coins).
			if (this.isCashLikePayment(payment) && !this.invoice_doc.is_return) {
				const req = this.sungasRoundCash(amount_to_pay - (this.flt(this.invoice_doc.rounding_adjustment) || 0));
				const more = getSmartTenderSuggestions(req, currency).filter((x) => x > req && x % 100 === 0);
				return [req, ...new Set(more)];
			}
			return getSmartTenderSuggestions(amount_to_pay, currency);
		},
		isCashLikePayment(payment) {
			if (!payment) {
				return false;
			}

			const configuredCashMOP = String(this.pos_profile?.posa_cash_mode_of_payment || "").toLowerCase();
			const mode = String(payment.mode_of_payment || "").toLowerCase();
			if (configuredCashMOP && mode === configuredCashMOP) {
				return true;
			}
			// Sungas posa-0035: the till marks every payment row type "Cash" (POS / Transfer too), so the
			// name decides; type only when there is no name.
			if (mode) {
				return mode.includes("cash");
			}
			return String(payment.type || "").toLowerCase() === "cash";
		},
		updateCreditChange(rawValue) {
			const changeLimit = Math.max(-this.diff_payment, 0);
			let requestedCredit = this.flt(Math.abs(rawValue) || 0, this.currency_precision);

			if (requestedCredit > changeLimit) {
				requestedCredit = changeLimit;
			}

			const remainingPaidChange = this.flt(changeLimit - requestedCredit, this.currency_precision);

			this.credit_change = requestedCredit ? -requestedCredit : 0;
			this.paid_change = remainingPaidChange;

			if (this.invoice_doc) {
				this.invoice_doc.credit_change = requestedCredit;
				this.invoice_doc.paid_change = remainingPaidChange;
			}
		},
		// Format currency value
		formatCurrency(value) {
			return this.$options.mixins[0].methods.formatCurrency.call(this, value, this.currency_precision);
		},
		// Get change amount for display
		get_change_amount() {
    		return Math.max(0, this.total_payments - (this.invoice_doc.rounded_total || this.invoice_doc.grand_total));
		},
		// Sync any invoices stored offline and show pending/synced counts
		async syncPendingInvoices() {
			const pending = getPendingOfflineInvoiceCount();
			if (pending) {
				this.eventBus.emit("show_message", {
					title: `${pending} invoice${pending > 1 ? "s" : ""} pending for sync`,
					color: "warning",
				});
				this.eventBus.emit("pending_invoices_changed", pending);
			}
			if (isOffline()) {
				// Don't attempt to sync while offline; just update the counter
				return;
			}
			const result = await syncOfflineInvoices();
			if (result && (result.synced || result.drafted)) {
				if (result.synced) {
					this.eventBus.emit("show_message", {
						title: `${result.synced} offline invoice${result.synced > 1 ? "s" : ""} synced`,
						color: "success",
					});
				}
				if (result.drafted) {
					this.eventBus.emit("show_message", {
						title: `${result.drafted} offline invoice${result.drafted > 1 ? "s" : ""} saved as draft`,
						color: "warning",
					});
				}
			}
			this.eventBus.emit("pending_invoices_changed", getPendingOfflineInvoiceCount());
		},
		get_print_formats() {
			frappe.call({
				method: "posawesome.posawesome.api.print_formats.get_print_formats",
				args: {
					doctype: "Sales Invoice",
				},
				callback: (r) => {
					this.print_formats = r.message;
				},
			});
		},
		set_print_format() {
			this.print_format = "";
			if (this.pos_profile.posa_print_format_rules && this.customer_info) {
				const rule = this.pos_profile.posa_print_format_rules.find(
					(r) => r.customer_group === this.customer_info.customer_group,
				);
				if (rule) {
					this.print_format = rule.print_format;
				}
			}
		},
	},
	// Lifecycle hook: created
	created() {
		// Register keyboard shortcut for payment
		this._shortcutHandlers = this._shortcutHandlers || {};
		this._shortcutHandlers.handlePaymentShortcut = this.handlePaymentShortcut.bind(this);
		document.addEventListener("keydown", this._shortcutHandlers.handlePaymentShortcut);
		this.syncPendingInvoices();
		this.eventBus.on("network-online", this.syncPendingInvoices);
		// Also sync when the server connection is re-established
		this.eventBus.on("server-online", this.syncPendingInvoices);
	},
	// Lifecycle hook: mounted
	mounted() {
		this.$nextTick(() => {
			// Listen to various event bus events for POS actions
			this.eventBus.on("send_invoice_doc_payment", (invoice_doc) => {
				this.invoice_doc = invoice_doc;
				// Sungas Phase-5: apply LPG cash-overage NOW (right after
				// invoice_doc lands here). Bumps invoice_doc.rounded_total
				// and rounding_adjustment before the default_payment
				// auto-fill below picks up the correct rounded amount.
				this._applyLpgCashOverageOnOpen();
				const default_payment = this.invoice_doc.payments.find((payment) => payment.default === 1);
				const hasReturnPayments = this.invoice_doc.payments.some(
					(payment) => Math.abs(this.flt(payment.amount || 0, this.currency_precision)) > 0,
				);
				this.is_credit_sale = false;
				this.is_write_off_change = false;
				if (invoice_doc.is_return) {
					this.is_return = true;
					this.is_credit_return = false;
					if (!hasReturnPayments) {
						// Reset all payment amounts to zero for returns
						invoice_doc.payments.forEach((payment) => {
							payment.amount = 0;
							payment.base_amount = 0;
						});
						// Set default payment to negative amount for returns
						if (default_payment) {
							const amount = invoice_doc.rounded_total || invoice_doc.grand_total;
							default_payment.amount = -Math.abs(amount);
							if (default_payment.base_amount !== undefined) {
								default_payment.base_amount = -Math.abs(amount);
							}
						}
					} else {
						this.ensureReturnPaymentsAreNegative();
					}
				} else if (default_payment) {
					// For regular invoices, set positive amount
					default_payment.amount = this.flt(
						invoice_doc.rounded_total || invoice_doc.grand_total,
						this.currency_precision,
					);
					this.is_credit_return = false;
				}
				this.initializeReturnValidity(invoice_doc);
				this.loyalty_amount = 0;
				this.redeemed_customer_credit = 0;
				// Only get addresses if customer exists
				if (invoice_doc.customer) {
					this.get_addresses();
				}
				this.get_sales_person_names();
			});
			this.eventBus.on("register_pos_profile", (data) => {
				this.pos_profile = data.pos_profile;
				this.stock_settings = data.stock_settings || {};
				this.get_mpesa_modes();
				this.get_print_formats();
			});
			this.eventBus.on("add_the_new_address", (data) => {
				const normalized = this.normalizeAddress(data);
				if (normalized) {
					const existing = this.addresses.filter((addr) => addr.name !== normalized.name);
					this.addresses = [...existing, normalized];
					if (this.invoice_doc) {
						this.invoice_doc.shipping_address_name = normalized.name;
					}
				}
			});
			this.eventBus.on("update_invoice_type", (data) => {
				this.invoiceType = data;
				if (this.invoice_doc && data !== "Order") {
					this.invoice_doc.posa_delivery_date = null;
					this.invoice_doc.posa_notes = null;
					this.invoice_doc.posa_authorization_code = null;
					this.invoice_doc.shipping_address_name = null;
				} else if (this.invoice_doc && data === "Order") {
					// Initialize delivery date to today when switching to Order type
					this.new_delivery_date = this.formatDateDisplay(frappe.datetime.now_date());
					this.update_delivery_date();
				}
				// Handle return invoices properly
				if (this.invoice_doc && data === "Return") {
					this.invoice_doc.is_return = 1;
					// Ensure payments are negative for returns
					this.ensureReturnPaymentsAreNegative();
					this.is_credit_return = false;
					this.return_valid_upto_date = null;
				}
			});
			this.eventBus.on("set_pos_settings", (data) => {
				this.pos_settings = data || {};
				if (this.invoice_doc && !this.invoice_doc.is_return) {
					this.initializeReturnValidity(this.invoice_doc);
				}
			});
			this.eventBus.on("set_mpesa_payment", (data) => {
				this.set_mpesa_payment(data);
			});
			this.eventBus.on("submit_payment_shortcut", this.handleSubmitPaymentShortcut);
			// Clear any stored invoice when parent emits clear_invoice
			this.eventBus.on("clear_invoice", () => {
				this.invoice_doc = "";
				this.is_return = false;
				this.is_credit_return = false;
				this.return_valid_upto_date = null;
			});
			// Scroll to top when payment view is shown
			this.eventBus.on("show_payment", this.handleShowPayment);
			// Sungas Phase-5: capture cashier-typed cash overage from the
			// cart so we can re-apply it after the pre-PAY load_invoice
			// round-trip wipes posa_amount_due on invoice_doc.items.
			this._lpgOverageByCode = this._lpgOverageByCode || new Map();
			this.eventBus.on("lpg_amount_due_changed", this._onLpgAmountDueChanged);
			this.eventBus.on("clear_invoice", this._clearLpgOverageStash);
		});
	},
	// Lifecycle hook: beforeUnmount
	beforeUnmount() {
		// Remove all event listeners
		this.eventBus.off("send_invoice_doc_payment");
		this.eventBus.off("register_pos_profile");
		this.eventBus.off("add_the_new_address");
		this.eventBus.off("update_invoice_type");
		this.eventBus.off("set_pos_settings");
		this.eventBus.off("set_mpesa_payment");
		this.eventBus.off("submit_payment_shortcut", this.handleSubmitPaymentShortcut);
		this.eventBus.off("clear_invoice");
		this.eventBus.off("network-online", this.syncPendingInvoices);
		this.eventBus.off("server-online", this.syncPendingInvoices);
		this.eventBus.off("show_payment", this.handleShowPayment);
		this.eventBus.off("lpg_amount_due_changed", this._onLpgAmountDueChanged);
		this.eventBus.off("clear_invoice", this._clearLpgOverageStash);
		this.clearBackgroundStatusCheck();
	},
	// Lifecycle hook: unmounted
	unmounted() {
		// Remove keyboard shortcut listener
		if (!this._shortcutHandlers) {
			return;
		}
		document.removeEventListener("keydown", this._shortcutHandlers.handlePaymentShortcut);
		this._shortcutHandlers = {};
	},
};
</script>

<style scoped>
.v-text-field {
	composes: pos-form-field;
}

/* Remove readonly styling */
.v-text-field--readonly {
	cursor: text;
}

.v-text-field--readonly:hover {
	background-color: transparent;
}

.cards {
	background-color: var(--surface-secondary) !important;
}

.submit-btn {
	position: relative;
}

.submit-btn:hover,
.submit-btn:focus,
.submit-btn:focus-visible,
.submit-btn:active {
	background-color: rgb(var(--v-theme-primary)) !important;
	color: rgb(var(--v-theme-on-primary)) !important;
	box-shadow: none;
}

.submit-btn:focus-visible {
	outline: 2px solid rgb(var(--v-theme-primary));
	outline-offset: 2px;
}

.submit-btn::before,
.submit-btn:hover::before,
.submit-btn:focus::before,
.submit-btn:focus-visible::before,
.submit-btn:active::before {
	opacity: 0 !important;
}

.submit-highlight {
	box-shadow: 0 0 0 4px rgb(var(--v-theme-primary));
	transition: box-shadow 0.3s ease-in-out;
}

.payment-method-btn:hover,
.payment-method-btn:focus,
.payment-method-btn:focus-visible,
.payment-method-btn:active {
	background-color: rgb(var(--v-theme-primary)) !important;
	color: rgb(var(--v-theme-on-primary)) !important;
	box-shadow: none;
}

.payment-method-btn::before,
.payment-method-btn:hover::before,
.payment-method-btn:focus::before,
.payment-method-btn:focus-visible::before,
.payment-method-btn:active::before {
	opacity: 0 !important;
}
</style>
