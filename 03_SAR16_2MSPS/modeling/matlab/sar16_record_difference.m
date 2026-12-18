function report=sar16_record_difference(A,B)
% Separate exact digital outputs from compiler-dependent analog roundoff.
assert(isequal(size(A),size(B)));
d=abs(A-B); discrete=[2:5 13:19 21:22 24:25 27:67];
report.max_by_column=max(d,[],1);
report.max_record_difference=max(d(:));
report.digital_column_differences=sum(any(A(:,discrete)~=B(:,discrete),2));
report.time_difference_s=max(max(d(:,[1 26])));
report.analog_voltage_difference_V=max(max(d(:,[6:12 20 23])));
for k=find(report.max_by_column>0)
    fprintf('Column %d: max difference %.17g, %d unequal rows\n',k,report.max_by_column(k),sum(d(:,k)>0));
end
end
